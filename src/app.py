import os
import logging
import json
import base64
from ds_security_validation.crypto_aes import CryptoAES
from ds_security_validation.utils import Utils
from ds_message_handler import message_processor
from application.business import business_logic
from ds_protobus.protobus_factory import ProtobusFactory

from domain.utils.data_sanitization_utils import deep_type_to_string

APP_NAME = os.getenv("APP_NAME", "default")
LOGGIN_LEVEL = os.getenv("LOGGIN_LEVEL", "INFO")
TOPICS = os.environ["TOPICS"]
TOPICS = TOPICS.split(",") if TOPICS else []
BUS_SECRET_NAME = os.environ["BUS_SECRET_NAME"]

utils = Utils("secretsmanager", "us-east-1")
secret = json.loads(utils.get_secret(BUS_SECRET_NAME))
key = base64.b64decode(secret["key"])
iv = base64.b64decode(secret["iv"])
crypto_aes = CryptoAES(key, iv)
protobus_factory = ProtobusFactory()

log_format = (
    f"%(asctime)s - [%(levelname)s] - {APP_NAME} - %(name)s - "
    "%(filename)s:%(lineno)d - %(funcName)s() - %(message)s"
)
logging.basicConfig(level=logging.getLevelName(LOGGIN_LEVEL), format=log_format)
logger = logging.getLogger(__name__)

message_handler = message_processor.MessageProcessor(
    cipher=crypto_aes, factory=protobus_factory
)


@message_handler.receive_message(TOPICS)
def handler(data, context):
    logger.info(f"data: {data}")
    response = business_logic(data, context)
    logger.info(f"response: {response}")
    return deep_type_to_string(response)
