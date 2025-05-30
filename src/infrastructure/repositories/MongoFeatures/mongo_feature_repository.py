from pymongo import MongoClient

class FeatureFlagRepository:
    def __init__(self, db: MongoClient):
        self._collection = db["features"]

    def get_flag(self, flag_key: str) -> dict | None:
        return self._collection.find_one({"name": flag_key})

    def list(self) -> list[dict]:
        return list(self._collection.find({}))

    def create_or_update(self, flag: dict) -> None:
        self._collection.update_one(
            {"name": flag["name"]},
            {"$set": flag},
            upsert=True
        )

    def delete(self, flag_key: str) -> None:
        self._collection.delete_one({"_id": flag_key})
        
    def exists(self, filter: str) -> bool:
        return self._collection.find_one(filter) is not None
