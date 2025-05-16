from infrastructure.dynamo_service import DynamoService
from infrastructure.utils.dynamo import DynamoItem, DynamoScanExpression


class ExternalUsersRepository:
    def __init__(self):
        self.table_name = "external_users"
        self.dynamo_service = DynamoService()
        
    def find_one(self, key: dict):
        if not key:
            raise ValueError('Key is required')
        
        item = self.dynamo_service.query(self.table_name, key)
        
        return DynamoItem.to_dict(item) if item else None
        
    def scan(self, filters: dict, projection_fields: list[str], options: dict = {}):
        expression = DynamoScanExpression(filters, projection_fields)
        
        return self.dynamo_service.scan(
            table_name=self.table_name,
            scan_expression=expression,
            limit=options.get("limit"),
            exclusive_start_key=options.get("cursor") if options.get("cursor") else None
        )
