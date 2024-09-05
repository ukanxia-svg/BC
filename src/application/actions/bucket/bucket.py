import time
import json
import logging
from result import Ok, Err
from application.actions.custom_action import register_action
from domain.utils.constants import (
    S3_BUCKET_CREDIT_NOTES,
    S3_BUCKET_INVOICES,
    JWT_SECRET_NAME,
    ErrorCode,
)
from ds_security_validation.bucket import S3Bucket
from ds_security_validation.utils import Utils
from ds_security_validation.verification import Verification
from jwcrypto import jwk

logger = logging.getLogger(__name__)


@register_action("billing-collect.generate_presigned_url_for_upload")
def generate_presigned_url_for_upload(data, context):
    try:
        s3 = S3Bucket(S3_BUCKET_CREDIT_NOTES)
        upload_url = s3.get_upload_url(data["name"], 3600)
        return Ok({"upload_url": upload_url})

    except Exception as ex:
        logger.error(f"Error generating presigned URL: {ex}")
        return Err(ErrorCode.INVALID_DATA.value)

def create_jwt(data: dict, verification: Verification) -> str:
    payload = {
        "files": data,
        "iat": int(time.time()),
        "exp": int(time.time()) + 60,
    }
    token = verification.create_security_token(claims=payload)
    return token

def transform_data(data, bucket_name):
    transformed_data = {bucket_name: []}
    
    for customer in data["customers"]:
        customer_name = customer["customerName"]
        files = customer["files"]
        
        transformed_data[bucket_name].append({customer_name: files})
    
    return transformed_data

@register_action("billing-collect.generate-token-for-download.in")
def generate_token_for_download(data, context):
    try:
        utils = Utils("secretsmanager", "us-east-1")
        k = json.loads(utils.get_secret(JWT_SECRET_NAME))
        key = jwk.JWK(**k)
        verification = Verification(k)
        new_data = transform_data(data, S3_BUCKET_INVOICES)
        token = create_jwt(new_data, verification)
        return Ok({"token": token})
    except Exception as ex:
        logger.error(f"Error generating token for download: {ex}")
        return Err(ErrorCode.INVALID_DATA.value)

