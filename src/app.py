import os
import logging
import json
import base64
from ds_security_validation.crypto_aes import CryptoAES
from ds_security_validation.utils import Utils
from ds_message_handler import message_processor
from application.business import business_logic
from application.useCases.features.feature_use_case import FeatureUseCase
from domain.utils.constants import SCHEMA_BILLING_MONGO
from ds_protobus.protobus_factory import ProtobusFactory
from infrastructure.mock.config import DEFAULT_FEATURES
from infrastructure.no_sql_session import NoSQLSessionManager
from infrastructure.repositories.MongoFeatures.mongo_feature_repository import FeatureFlagRepository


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

def seed_feature_flags():
    with NoSQLSessionManager(SCHEMA_BILLING_MONGO) as session:
        repo = FeatureFlagRepository(session.db)
        svc  = FeatureUseCase(repo)
        for flag in DEFAULT_FEATURES:
            exists = repo.exists({"name": flag["name"]})
            if not exists:
                svc._repo.create_or_update(flag)
        
        svc.reload()

seed_feature_flags()

@message_handler.receive_message(TOPICS)
def handler(data, context):
    logger.info(f"data: {data}")
    tools = {"message_handler": message_handler}
    response = business_logic(data, context, tools)
    logger.info(f"response: {response}")
    return response

