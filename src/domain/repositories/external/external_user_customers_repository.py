from infrastructure.dynamo_service import DynamoService
from infrastructure.utils.dynamo import DynamoScanExpression


class ExternalUserCustomersRepository:
    def __init__(self):
        self.table_name = "user_customers"
        self.dynamo_service = DynamoService()
        
    def find(self, filters: dict, projection_fields: list[str], options: dict = {}, cursor=None):
        expression = DynamoScanExpression(filters, projection_fields)
        
        return self.dynamo_service.query(
            self.table_name,
            expression,
            options.get("limit"),
            cursor
        )
        
    def create(self, data: dict):
        return self.dynamo_service.create(self.table_name, data)
    
    def delete(self, key: dict):
        return self.dynamo_service.delete(self.table_name, key)