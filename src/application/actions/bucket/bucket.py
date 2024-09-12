import json
import logging
import time
from result import Ok, Err
from application.actions.custom_action import register_action
from domain.utils.constants import S3_BUCKET_CREDIT_NOTES, ErrorCode, JWT_SECRET_NAME
from ds_security_validation.bucket import S3Bucket
from ds_security_validation.verification import Verification
from ds_security_validation.utils import Utils

logger = logging.getLogger(__name__)


def create_jwt_upload_file(data: str, verification: Verification) -> str:
    payload = {
        "bucket": S3_BUCKET_CREDIT_NOTES,
        "key": data,
        "iat": int(time.time()),
        "exp": int(time.time()) + 10,
    }
    token = verification.create_security_token(claims=payload)
    return token


@register_action("billing-collect.token-for-upload.get.in")
def generate_presigned_url_for_upload(data, context):
    try:
        utils = Utils("secretsmanager", "us-east-1")
        k = json.loads(utils.get_secret(JWT_SECRET_NAME))
        verification = Verification(k)
        token = create_jwt_upload_file(data.get("name"), verification)

        return Ok(token)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")
