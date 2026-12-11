import json
import logging
import os
import uuid

logger = logging.getLogger()
logger.setLevel(os.environ.get("LOG_LEVEL", "INFO"))

ALLOWED_TYPES = {"duplicate_charge", "item_not_received", "suspicious_transaction"}
REQUIRED_FIELDS = ("customer_id", "transaction_id", "dispute_type", "message")
MAX_MESSAGE_LENGTH = 2000


def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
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

    dispute_id = "dsp-" + uuid.uuid4().hex[:12]
    logger.info(json.dumps({
        "msg": "dispute_received",
        "dispute_id": dispute_id,
        "customer_id": payload["customer_id"],
        "transaction_id": payload["transaction_id"],
        "dispute_type": payload["dispute_type"],
        "message_length": len(payload["message"]),
    }))

    return response(202, {
        "dispute_id": dispute_id,
        "status": "RECEIVED",
        "note": "Not stored yet. Database arrives on Day 4.",
    })


def get_dispute(event):
    dispute_id = (event.get("pathParameters") or {}).get("dispute_id")
    return response(200, {
        "dispute_id": dispute_id,
        "status": "NOT_STORED_YET",
        "note": "Lookup arrives on Day 4.",
    })


def lambda_handler(event, context):
    route = event.get("routeKey")
    logger.info(json.dumps({"msg": "request", "route": route, "request_id": context.aws_request_id}))

    if route == "POST /disputes":
        return create_dispute(event)
    if route == "GET /disputes/{dispute_id}":
        return get_dispute(event)
    return response(404, {"error": "route_not_found"})