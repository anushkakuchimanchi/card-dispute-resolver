import json
import logging
import os

logger = logging.getLogger()
logger.setLevel(os.environ.get("LOG_LEVEL", "INFO"))

_cold_start = True


def lambda_handler(event, context):
    global _cold_start
    was_cold = _cold_start
    _cold_start = False

    logger.info(json.dumps({
        "msg": "hello invoked",
        "cold_start": was_cold,
        "request_id": context.aws_request_id,
        "event": event,
    }))

    return {
        "statusCode": 200,
        "body": json.dumps({
            "message": "hello from the dispute resolver",
            "cold_start": was_cold,
        }),
    }