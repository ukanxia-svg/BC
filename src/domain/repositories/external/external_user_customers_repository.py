from infrastructure.dynamo_service import DynamoService
from infrastructure.dynamo_service import DynamoScanExpression

class ExternalUserCustomersRepository:
    def __init__(self):
        self.table_name = "user_customers"
        self.dynamo_service = DynamoService()
        
    def find(self, key: dict = None, filter: dict = None, projection_fields: list[str] = None, options: dict = None):
        opts = options if isinstance(options, dict) else {}
        limit = opts.get("limit")
        cursor = opts.get("cursor")

        result = self.dynamo_service.query(
            self.table_name,
            key=key,
            filter=filter or {},
            projection_fields=projection_fields or [],
            limit=limit,
            exclusive_start_key=cursor
        )
        
        return result["items"] if "items" in result else []
    

    def scan(self, filter: dict = None, projection_fields: list[str] = None, options: dict = None):
        opts = options if isinstance(options, dict) else {}
        limit = opts.get("limit")
        cursor = opts.get("cursor")

        result = self.dynamo_service.scan(
            table_name=self.table_name,
            scan_expression=DynamoScanExpression(
                filters=filter or {},
                projection_fields=projection_fields or []
            ),
            limit=limit
        ) or {}

        return result.get("items", [])

        
    def create(self, data: dict):
        return self.dynamo_service.create(self.table_name, data)
    
    def create_many(self, items: list[dict]):
        return self.dynamo_service.create_many(self.table_name, items)
    
    def delete(self, key: dict):
        return self.dynamo_service.delete(self.table_name, key)
    
    def batch_create(self, items: list[dict]):
        return self.dynamo_service.batch_create(self.table_name, items)
    
    def delete_many(self, items: list[dict]):
        return self.dynamo_service.delete_many(self.table_name, items)