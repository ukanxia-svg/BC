import os
import json
from pymongo import MongoClient

from ds_security_validation.utils import Utils

CONNECTION_STRING = None

class NoSQLSessionManager:

    def __init__(self, db_name) -> None:
        global CONNECTION_STRING
        if CONNECTION_STRING is None:
            utils = Utils("secretsmanager", "us-east-1") 
            DB_SECRET = json.loads(utils.get_secret(os.environ["NO_SQL_SECRET_NAME"]))
            CONNECTION_STRING = DB_SECRET["connection_string"]
            if os.getenv("ENVIRONMENT") == "local" and not os.getenv("AWS_PROFILE") == "devops":
                CONNECTION_STRING = CONNECTION_STRING.replace(CONNECTION_STRING.split("@")[1].split(":")[0], "localhost")
                CONNECTION_STRING = CONNECTION_STRING.replace("27017", "1054")

        self.client = MongoClient(CONNECTION_STRING)
        self.db = self.client[db_name] 

    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_value, traceback):
        print("Closing MongoDB connection")
        self.client.close()