from infrastructure.dynamo_service import DynamoService

class ExternalUserCustomersRepository:
    def __init__(self):
        self.table_name = "user_customers"
        self.dynamo_service = DynamoService()
        
    def find(self, key: dict, filter: dict, projection_fields: list[str], options: dict = {}):
        return self.dynamo_service.query(
            self.table_name,
            key,
            filter,
            projection_fields,
            options.get("limit"),
            options.get("cursor")
        )
        
    def create(self, data: dict):
        return self.dynamo_service.create(self.table_name, data)
    
    def delete(self, key: dict):
        return self.dynamo_service.delete(self.table_name, key)