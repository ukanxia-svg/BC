import os
import logging
import json

from security_validation.crypto import Crypto
from security_validation.utils import Utils
from message_handler import kafka_connect
from application.business import business_logic


APP_NAME = os.getenv("APP_NAME", "worker")
LOGGIN_LEVEL = os.getenv("LOGGIN_LEVEL", "DEBUG")
TOPICS = os.environ["TOPICS"].split(",") 
BUS_SECRET_NAME = os.environ["BUS_SECRET_NAME"]


utils = Utils("secretsmanager","us-east-1")
secrets = json.loads( utils.get_secret(BUS_SECRET_NAME))
private = secrets["private"].replace('\\\\n', '\n')
crypto = Crypto(private)
 

log_format = (
    f"%(asctime)s - [%(levelname)s] - {APP_NAME} - %(name)s - "
    "%(filename)s:%(lineno)d - %(funcName)s() - %(message)s"
)
logging.basicConfig(level=logging.getLevelName(LOGGIN_LEVEL), format=log_format)
logger = logging.getLogger(__name__)


message_handler = kafka_connect.KafkaConnect()
 

@message_handler.receive_messages_d(TOPICS, crypto)
def handler(data, context):
    return business_logic(data, context) 
