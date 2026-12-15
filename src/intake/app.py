import json
import logging
import os
import uuid
from datetime import datetime, timezone
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Attr, Key
from botocore.exceptions import ClientError

logger = logging.getLogger()
logger.setLevel(os.environ.get("LOG_LEVEL", "INFO"))

ALLOWED_TYPES = {"duplicate_charge", "item_not_received", "suspicious_transaction"}
REQUIRED_FIELDS = ("customer_id", "transaction_id", "dispute_type", "message")
MAX_MESSAGE_LENGTH = 2000

_dynamodb = None


def get_table(env_var):
    global _dynamodb
    if _dynamodb is None:
        _dynamodb = boto3.resource("dynamodb")
    return _dynamodb.Table(os.environ[env_var])


def json_default(value):
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    raise TypeError(f"Cannot serialize {type(value)}")


def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body, default=json_default),
    }


def validate(payload):
    errors = []
    for field in REQUIRED_FIELDS:
        value = payload.get(field)
        if not isinstance(value, str) or not value.strip():
            errors.append(f"{field} is required and must be a non-empty string")

    dispute_type = payload.get("dispute_type")
    if isinstance(dispute_type, str) and dispute_type not in ALLOWED_TYPES:
        errors.append(f"dispute_type must be one of {sorted(ALLOWED_TYPES)}")

    message = payload.get("message")
    if isinstance(message, str) and len(message) > MAX_MESSAGE_LENGTH:
        errors.append(f"message must be at most {MAX_MESSAGE_LENGTH} characters")

    return errors


def find_transaction(customer_id, transaction_id):
    result = get_table("TRANSACTIONS_TABLE").query(
        KeyConditionExpression=Key("customer_id").eq(customer_id),
        FilterExpression=Attr("txn_id").eq(transaction_id),
    )
    items = result.get("Items", [])
    return items[0] if items else None


def create_dispute(event):
    try:
        payload = json.loads(event.get("body") or "")
    except json.JSONDecodeError:
        return response(400, {"error": "invalid_json", "details": ["Body must be valid JSON"]})

    if not isinstance(payload, dict):
        return response(400, {"error": "invalid_json", "details": ["Body must be a JSON object"]})

    errors = validate(payload)
    if errors:
        logger.info(json.dumps({"msg": "validation_failed", "error_count": len(errors)}))
        return response(400, {"error": "validation_failed", "details": errors})

    try:
        transaction = find_transaction(payload["customer_id"], payload["transaction_id"])
    except ClientError as err:
        code = err.response["Error"]["Code"]
        logger.error(json.dumps({"msg": "transaction_lookup_failed", "error_code": code}))
        return response(500, {"error": "storage_error"})

    if transaction is None:
        logger.info(json.dumps({"msg": "transaction_not_found",
                                "customer_id": payload["customer_id"],
                                "transaction_id": payload["transaction_id"]}))
        return response(404, {"error": "transaction_not_found"})

    dispute_id = "dsp-" + uuid.uuid4().hex[:12]
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    item = {
        "dispute_id": dispute_id,
        "customer_id": payload["customer_id"],
        "transaction_id": payload["transaction_id"],
        "dispute_type": payload["dispute_type"],
        "message": payload["message"],
        "amount_minor": transaction["amount_minor"],
        "merchant": transaction["merchant"],
        "status": "RECEIVED",
        "created_at": now,
        "updated_at": now,
    }

    try:
        get_table("DISPUTES_TABLE").put_item(
            Item=item,
            ConditionExpression="attribute_not_exists(dispute_id)",
        )
    except ClientError as err:
        code = err.response["Error"]["Code"]
        logger.error(json.dumps({"msg": "dispute_store_failed", "dispute_id": dispute_id, "error_code": code}))
        return response(500, {"error": "storage_error"})

    logger.info(json.dumps({
        "msg": "dispute_stored",
        "dispute_id": dispute_id,
        "customer_id": payload["customer_id"],
        "transaction_id": payload["transaction_id"],
        "dispute_type": payload["dispute_type"],
        "message_length": len(payload["message"]),
    }))

    return response(202, {"dispute_id": dispute_id, "status": "RECEIVED"})


def get_dispute(event):
    dispute_id = (event.get("pathParameters") or {}).get("dispute_id")
    if not dispute_id:
        return response(400, {"error": "dispute_id_required"})

    try:
        result = get_table("DISPUTES_TABLE").get_item(Key={"dispute_id": dispute_id})
    except ClientError as err:
        code = err.response["Error"]["Code"]
        logger.error(json.dumps({"msg": "dispute_read_failed", "dispute_id": dispute_id, "error_code": code}))
        return response(500, {"error": "storage_error"})

    item = result.get("Item")
    if item is None:
        return response(404, {"error": "dispute_not_found"})
    return response(200, item)


def lambda_handler(event, context):
    route = event.get("routeKey")
    logger.info(json.dumps({"msg": "request", "route": route, "request_id": context.aws_request_id}))

    if route == "POST /disputes":
        return create_dispute(event)
    if route == "GET /disputes/{dispute_id}":
        return get_dispute(event)
    return response(404, {"error": "route_not_found"})