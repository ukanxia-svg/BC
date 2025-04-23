from boto3.dynamodb.types import TypeDeserializer, TypeSerializer
from datetime import datetime

class DynamoItem:
    @staticmethod
    def to_dict(item: dict) -> dict:
        if not isinstance(item, dict):
            raise ValueError(f"Expected a dictionary, but got {type(item)}: {item}")
        deserializer = TypeDeserializer()
        return {key: deserializer.deserialize(value) for key, value in item.items()}

    @staticmethod
    def from_dict(data: dict) -> dict:
        if not isinstance(data, dict):
            raise ValueError(f"Expected a dictionary, but got {type(data)}: {data}")
        serializer = TypeSerializer()
        result = {}
        for key, value in data.items():
            if isinstance(value, datetime):
                result[key] = serializer.serialize(value.isoformat())
            else:
                try:
                    result[key] = serializer.serialize(value)
                except Exception:
                    result[key] = serializer.serialize(str(value))
        return result

class DynamoUpdateExpression:
    def __init__(self, data: dict):
        self.data = data
        self.expression_attribute_names = {}
        self.expression_attribute_values = {}
        self.update_expression = "SET "
        self._serialize_update_expression()

    def _serialize_update_expression(self):
        for key, value in self.data.items():
            attribute_name = f"#{key}"
            attribute_value = f":{key}"

            self.expression_attribute_names[attribute_name] = key
            try: self.expression_attribute_values[attribute_value] = TypeSerializer().serialize(value)
            except Exception: self.expression_attribute_values[attribute_value] = TypeSerializer().serialize(str(value))

            self.update_expression += f"{attribute_name} = {attribute_value}, "

        self.update_expression = self.update_expression.rstrip(", ")

    def get_serialized_expression(self):
        return {
            "ExpressionAttributeNames": self.expression_attribute_names,
            "ExpressionAttributeValues": self.expression_attribute_values,
            "UpdateExpression": self.update_expression
        }