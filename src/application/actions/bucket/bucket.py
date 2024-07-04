import logging
from result import Ok, Err
from application.actions.custom_action import register_action
from domain.utils.constants import (
    S3_BUCKET_CREDIT_NOTES,
    ErrorCode,
)
from ds_security_validation.bucket import S3Bucket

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
