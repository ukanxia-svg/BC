import boto3
import botocore

from domain.exceptions.invalid_parameter import InvalidParameterException
from infrastructure.utils.dynamo import DynamoItem, DynamoUpdateExpression

class DynamoService():
    
    def __init__(self, credentials: dict):
        self.client = boto3.client('dynamodb', **credentials.to_dict())

    async def get_item(self, table_name, key):
        if not key:
            raise ValueError('Key is required')
                
        response = self.client.get_item(
            TableName=table_name,
            Key=DynamoItem.from_dict(key)
        )
        
        item = response.get('Item', None)
        
        return DynamoItem.to_dict(item) if item else None
    
    async def update_item(self, table_name, key, attributes):
        try:
            serialized_expression = DynamoUpdateExpression(attributes).get_serialized_expression()
            response = self.client.update_item(
                TableName=table_name,
                Key=DynamoItem.from_dict(key),
                ExpressionAttributeNames=serialized_expression['ExpressionAttributeNames'],
                ExpressionAttributeValues=serialized_expression['ExpressionAttributeValues'],
                UpdateExpression=serialized_expression['UpdateExpression'],
                ReturnValues='ALL_NEW'
            )
            
            attributes = response.get('Attributes', None)
            
            return DynamoItem.to_dict(attributes) if attributes else None
        except Exception as e:
            match e:
                case botocore.exceptions.ParamValidationError():
                    raise InvalidParameterException('Conditional check failed')
                case _:
                    raise e