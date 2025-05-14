import boto3
import botocore

from domain.exceptions.invalid_parameter import InvalidParameterException
from infrastructure.utils.dynamo import DynamoItem, DynamoScanExpression, DynamoUpdateExpression

class DynamoService():
    
    def __init__(self):
        self.client = boto3.client('dynamodb')

    def get_item(self, table_name, key):
        if not key:
            raise ValueError('Key is required')
                
        response = self.client.get_item(
            TableName=table_name,
            Key=DynamoItem.from_dict(key)
        )
        
        item = response.get('Item', None)
        
        return DynamoItem.to_dict(item) if item else None
    
    def create(self, table_name, item):        
        try:
            response = self.client.put_item(
                TableName=table_name,
                Item=DynamoItem.from_dict(item),
            )

            if response['ResponseMetadata']['HTTPStatusCode'] != 200:
                raise Exception('Error creating item in DynamoDB')
            
            return response
        
        except Exception as e:
            raise e
                
    def update_item(self, table_name, key, attributes):
        print('update_item', key, attributes)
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
    
    def scan(self, table_name, scan_expression: DynamoScanExpression, limit, exclusive_start_key=None):
        serialized = scan_expression.get_serialized_expression()
                
        kwargs = {
            "TableName": table_name,
            **serialized
        }
        
        if limit:
            kwargs["Limit"] = limit

        if exclusive_start_key:
            kwargs["ExclusiveStartKey"] = exclusive_start_key
            
        response = self.client.scan(**kwargs)
        
        result = {
            "items": [DynamoItem.to_dict(item) for item in response.get("Items", [])],
        }
        
        if "LastEvaluatedKey" in response:
            result["cursor"] = DynamoItem.to_dict(response["LastEvaluatedKey"])
        
        return result

    def query(self, table_name: str, key_condition_expression, filter_expression=None, limit: int = None, exclusive_start_key: dict = None ) -> dict:
        kwargs = {
            'TableName': table_name,
            'KeyConditionExpression': key_condition_expression
        }
        
        if filter_expression is not None:
            kwargs['FilterExpression'] = filter_expression
        
        if limit is not None:
            kwargs['Limit'] = limit
        
        if exclusive_start_key:
            kwargs['ExclusiveStartKey'] = exclusive_start_key

        response = self.client.query(**kwargs)
        items = [DynamoItem.to_dict(it) for it in response.get('Items', [])]
        result = {'items': items}
        
        if 'LastEvaluatedKey' in response:
            result['cursor'] = DynamoItem.to_dict(response['LastEvaluatedKey'])
        
        return result
    
    def delete_item(self, table_name: str, key: dict) -> None:
        if not key:
            raise ValueError('Key is required')
        
        response = self.client.delete_item(
            TableName=table_name,
            Key=DynamoItem.from_dict(key)
        )
        
        if response['ResponseMetadata']['HTTPStatusCode'] != 200:
            raise Exception('Error deleting item in DynamoDB')
        
        return True