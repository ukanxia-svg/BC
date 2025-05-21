from infrastructure.dynamo_service import DynamoService
from infrastructure.utils.dynamo import DynamoItem, DynamoScanExpression


class ExternalUsersRepository:
    def __init__(self):
        self.table_name = "external_users"
        self.dynamo_service = DynamoService()
        
    def find_one(self, key: dict):
        if not key:
            raise ValueError('Key is required')
        
        result = self.dynamo_service.query(self.table_name, key)
        
        if "items" in result and len(result["items"]) > 0:
            return result["items"][0]
        
        return None
        
    def scan(self, filters: dict, projection_fields: list[str], options: dict = {}):
        expression = DynamoScanExpression(filters, projection_fields)
        
        return self.dynamo_service.scan(
            table_name=self.table_name,
            scan_expression=expression,
            limit=options.get("limit"),
            exclusive_start_key=options.get("cursor") if options.get("cursor") else None
        )
        
    def update_item(self, key: dict, data: dict):
        if not key:
            raise ValueError('Key is required')
        
        if not data:
            raise ValueError('Data is required')
        
        return self.dynamo_service.update_item(self.table_name, key, data)
