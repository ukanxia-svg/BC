from pymongo import MongoClient

class FeatureFlagRepository:
    def __init__(self, db: MongoClient):
        self._col = db["features"]

    def get_flag(self, flag_key: str) -> dict | None:
        return self._col.find_one({"name": flag_key})

    def list(self) -> list[dict]:
        return list(self._col.find({}))

    def create_or_update(self, flag: dict) -> None:
        self._col.update_one(
            {"name": flag["name"]},
            {"$set": flag},
            upsert=True
        )

    def delete(self, flag_key: str) -> None:
        self._col.delete_one({"_id": flag_key})
