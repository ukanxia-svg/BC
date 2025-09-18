import boto3
import botocore

from domain.exceptions.invalid_parameter import InvalidParameterException
from infrastructure.utils.dynamo import DynamoItem, DynamoKeyConditionExpressionBuilder, DynamoScanExpression, DynamoUpdateExpression
from utils.constants import ERROR_MESSAGE, KEY_REQUIRED_ERROR, CREATE_ITEM_ERROR, DELETE_ITEM_ERROR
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
                    raise RuntimeError(CREATE_ITEM_ERROR)
                
                return item
            
            except Exception:
                raise
        
    def create_many(self, table_name, payload: list[dict]):
        errors = []
        items = []
        
        for item in payload:
            try:
                response = self.create(table_name, item)
                items.append(response)
            except Exception as e:
                errors.append({
                    "item": item,
                    "error": str(e)
                })

        return {
            'errors': errors,
            'items': items
        }
                
    def update_item(self, table_name, key, attributes):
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
            
            
        print("***kwargs", kwargs)
                        
        response = self.client.scan(**kwargs)
        
        result = {
            "items": [DynamoItem.to_dict(item) for item in response.get("Items", [])],
        }
        
        if "LastEvaluatedKey" in response:
            result["cursor"] = DynamoItem.to_dict(response["LastEvaluatedKey"])
        
        return result

    def query(
        self,
        table_name: str,
        key: dict,
        filter: dict = None,
        projection_fields: list[str] = None,
        limit: int = None,
        exclusive_start_key = None
    ) -> dict:
        key_expr = DynamoKeyConditionExpressionBuilder(key).build()

        kwargs = {
            "TableName": table_name,
            "KeyConditionExpression": key_expr["KeyConditionExpression"],
            "ExpressionAttributeNames": key_expr["ExpressionAttributeNames"],
            "ExpressionAttributeValues": key_expr["ExpressionAttributeValues"],
        }


        if filter or projection_fields:
            scan_expr = DynamoScanExpression(filter or {}, projection_fields or [])
            serialized = scan_expr.get_serialized_expression()

            if "FilterExpression" in serialized:
                kwargs["FilterExpression"] = serialized["FilterExpression"]

            kwargs["ExpressionAttributeNames"].update(serialized.get("ExpressionAttributeNames", {}))
            kwargs["ExpressionAttributeValues"].update(serialized.get("ExpressionAttributeValues", {}))

            if "ProjectionExpression" in serialized:
                kwargs["ProjectionExpression"] = serialized["ProjectionExpression"]

        if limit:
            kwargs["Limit"] = limit
            
        if exclusive_start_key:
            kwargs["ExclusiveStartKey"] = exclusive_start_key
            
        print("***kwargs", kwargs)

        result = self.client.query(**kwargs)
        
        response = {
            "items": [DynamoItem.to_dict(i) for i in result.get("Items", [])],
        }
                
        if "LastEvaluatedKey" in result:
            response["cursor"] = DynamoItem.to_dict(result["LastEvaluatedKey"])

        return response
    
    def delete_item(self, table_name: str, key: dict) -> bool:
            if not key:
                raise ValueError(KEY_REQUIRED_ERROR)
            
            response = self.client.delete_item(
                TableName=table_name,
                Key=DynamoItem.from_dict(key)
            )
            
            if response['ResponseMetadata']['HTTPStatusCode'] != 200:
                raise RuntimeError(DELETE_ITEM_ERROR)
            
            return True
    
    def batch_create(self, table_name: str, items: list[dict]) -> dict:
        if not items:
            raise ValueError('Items list is required')

        put_requests = [
            {'PutRequest': {'Item': DynamoItem.from_dict(item)}}
            for item in items
        ]
        
        errors = []
        success = []
        
        for i in range(0, len(put_requests), 25):
            batch = put_requests[i : i + 25]
            response = self.client.batch_write_item(RequestItems={table_name: batch})
            
            unprocessed_raw = response.get('UnprocessedItems', {}).get(table_name, [])
            unprocessed = [
                DynamoItem.to_dict(req['PutRequest']['Item'])
                for req in unprocessed_raw
            ]
            
            if unprocessed:
                errors.extend(unprocessed)
                
            success.extend([item for item in items if item not in unprocessed])
        
        return {
            'errors': errors,
            'items': success
        }

    def batch_put(
        self,
        table_name: str,
        items: list[dict],
        return_items: bool = False
    ) -> dict:
        if not items:
            raise ValueError('Items list is required')

        put_requests = [
            {'PutRequest': {'Item': DynamoItem.from_dict(item)}}
            for item in items
        ]

        unprocessed_raw = []

        for i in range(0, len(put_requests), 25):
            batch = put_requests[i : i + 25]
            response = self.client.batch_write_item(RequestItems={table_name: batch})
            unprocessed_raw.extend(response.get('UnprocessedItems', {}).get(table_name, []))

        unprocessed = [
            DynamoItem.to_dict(req['PutRequest']['Item'])
            for req in unprocessed_raw
        ]

        if not return_items:
            return {'UnprocessedItems': unprocessed}

        processed = [item for item in items if item not in unprocessed]
        return {
            'errors': unprocessed,
            'items': processed
        }
        
    def delete_many(self, table_name: str, items: list[dict]) -> dict:
        if not items:
            raise ValueError('Items list is required')

        errors = []
        success = []
        
        for item in items:
            try:
                self.client.delete_item(
                    TableName=table_name,
                    Key=DynamoItem.from_dict(item)
                )
                success.append(item)
            except Exception as e:
                errors.append({
                    "item": item,
                    "error": str(e)
                })
        
        return {
            'errors': errors,
            'items': success
        }
        