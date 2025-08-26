from boto3.dynamodb.types import TypeDeserializer, TypeSerializer
from typing import Any, Dict
from boto3.dynamodb.conditions import Key
from datetime import datetime
from collections.abc import Sequence

from utils.constants import AND_OPERATOR, CONTAINS_OPERATOR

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

class DynamoScanExpression:
    def __init__(self, filters: dict, projection_fields: list[str]):
        self.filters = filters
        self.projection_fields = projection_fields
        self.expression_attribute_names = {}
        self.expression_attribute_values = {}
        self.filter_expression = ""
        self.projection_expression = ""
        self._serialize()

    def _serialize(self):
        self.filter_expression = self._serialize_filter_expression(self.filters)
        self._serialize_projection_expression()

    def _serialize_filter_expression(self, expr):
        serializer = TypeSerializer()

        def parse(expr):
            if isinstance(expr, dict):
                return self._parse_dict_expression(expr, serializer, parse)
            raise ValueError(f"Unsupported filter expression: {expr}")

        return parse(expr)
    
    def _parse_dict_expression(self, expr, serializer, parse_fn):
        """Parse dictionary-based filter expressions."""
        parts = []

        for key, value in expr.items():
            if key == "$and":
                parts.append(self._handle_and_operator(value, parse_fn))
            elif key == "$or":
                parts.append(self._handle_or_operator(value, parse_fn))
            elif key == CONTAINS_OPERATOR:
                parts.append(self._handle_contains_operator(value, serializer))
            elif key == "$in":
                parts.append(self._handle_in_operator(value, serializer))
            elif isinstance(value, dict) and "$in" in value:
                parts.append(self._handle_nested_in_operator(key, value, serializer))
            else:
                parts.append(self._handle_equality_operator(key, value, serializer))

        return " AND ".join(parts)
    
    def _handle_and_operator(self, value, parse_fn):
        """Handle $and logical operator."""
        sub = [parse_fn(sub_expr) for sub_expr in value]
        return AND_OPERATOR.join(sub) if len(sub) == 1 else f"({AND_OPERATOR.join(sub)})"
    
    def _handle_or_operator(self, value, parse_fn):
        """Handle $or logical operator."""
        values = value if isinstance(value, list) else [value]
        sub = [parse_fn(sub_expr) for sub_expr in values]
        return " OR ".join(sub) if len(sub) == 1 else f"({' OR '.join(sub)})"
    
    def _handle_contains_operator(self, value, serializer):
        """Handle contains operator."""
        subparts = []
        value_placeholder = ":contains_value"
        for field in value["fields"]:
            name_placeholder = f"#{field}"
            self.expression_attribute_names[name_placeholder] = field
            subparts.append(f"contains({name_placeholder}, {value_placeholder})")
        self.expression_attribute_values[value_placeholder] = serializer.serialize(value["value"])
        return f"({' OR '.join(subparts)})"
    
    def _handle_in_operator(self, value, serializer):
        """Handle $in operator."""
        field = value.get("field")
        values = value.get("values", [])
        name_placeholder = f"#{field}"
        self.expression_attribute_names[name_placeholder] = field
        in_placeholders = []
        for idx, v in enumerate(values):
            vp = f":{field}_in_{idx}"
            self.expression_attribute_values[vp] = serializer.serialize(v)
            in_placeholders.append(vp)
        return f"{name_placeholder} IN ({', '.join(in_placeholders)})"
    
    def _handle_nested_in_operator(self, field_name, value, serializer):
        """Handle nested $in operator."""
        values = value["$in"] or []
        name_placeholder = f"#{field_name}"
        self.expression_attribute_names[name_placeholder] = field_name
        in_placeholders = []
        for idx, v in enumerate(values):
            vp = f":{field_name}_in_{idx}"
            self.expression_attribute_values[vp] = serializer.serialize(v)
            in_placeholders.append(vp)
        return f"{name_placeholder} IN ({', '.join(in_placeholders)})"
    
    def _handle_equality_operator(self, key, value, serializer):
        """Handle equality operator."""
        name_placeholder = f"#{key}"
        value_placeholder = f":{key}"
        self.expression_attribute_names[name_placeholder] = key
        self.expression_attribute_values[value_placeholder] = serializer.serialize(value)
        return f"{name_placeholder} = {value_placeholder}"

    def _serialize_projection_expression(self):
        if self.projection_fields:
            self.projection_expression = ", ".join(f"#{f}" for f in self.projection_fields)
            for field in self.projection_fields:
                self.expression_attribute_names[f"#{field}"] = field

    def get_serialized_expression(self):
        result = {"ExpressionAttributeNames": self.expression_attribute_names}

        if self.filter_expression:
            result["FilterExpression"] = self.filter_expression

            if self.expression_attribute_values:
                result["ExpressionAttributeValues"] = self.expression_attribute_values

        if self.projection_expression:
            result["ProjectionExpression"] = self.projection_expression

        return result
    
class DynamoFilterBuilder:
    @staticmethod
    def from_raw_filters(filters) -> dict:
        if not filters:
            return {}

        if isinstance(filters, dict):
            return DynamoFilterBuilder._parse_dict_filters(filters)
            
        if isinstance(filters, list):
            return DynamoFilterBuilder._parse_list_filters(filters)

        raise ValueError("Unsupported filter structure")
    
    @staticmethod
    def _parse_dict_filters(filters):
        """Parse dictionary-based filters."""
        parsed = {}

        for key, val in filters.items():
            if key in ("$or", "$and"):
                sub = DynamoFilterBuilder._handle_logical_operators(key, val)
                parsed[key] = sub
                return parsed
            else:
                return {"$and": [{key: val}]}
    
    @staticmethod
    def _handle_logical_operators(key, val):
        """Handle $or and $and logical operators."""
        if isinstance(val, dict):
            sub = []
            for k, v in val.items():
                sub.append({
                    CONTAINS_OPERATOR: {
                        "fields": [k],
                        "value": v
                    }
                })
            return sub
        elif isinstance(val, list):
            return [DynamoFilterBuilder.from_raw_filters(subfilter) for subfilter in val]
        else:
            raise ValueError(f"{key} expects dict or list")
    
    @staticmethod
    def _parse_list_filters(filters):
        """Parse list-based filters."""
        tree = {"$and": []}

        for f in filters:
            operator_data = DynamoFilterBuilder._extract_operator_data(f)
            op = operator_data.get("operator")
            field = operator_data.get("field")
            value = operator_data.get("value")
            fields_list = operator_data.get("fields")
            
            DynamoFilterBuilder._process_operator(tree, op, field, value, fields_list)

        return tree if tree["$and"] else {}
    
    @staticmethod
    def _extract_operator_data(f):
        """Extract operator data from various input formats."""
        if isinstance(f, dict):
            return f
        elif hasattr(f, 'dict'):
            return f.dict()
        else:
            return {
                "operator": getattr(f, 'operator', None),
                "field": getattr(f, 'field', None),
                "value": getattr(f, 'value', None),
                "fields": getattr(f, 'fields', None)
            }
    
    @staticmethod
    def _process_operator(tree, op, field, value, fields_list):
        """Process different types of operators."""
        if op == "eq":
            DynamoFilterBuilder._handle_eq_operator(tree, field, value)
        elif op == "ne":
            tree["$and"].append({"$ne": {field: value}})
        elif op == "contains":
            DynamoFilterBuilder._handle_contains_operator(tree, field, value, fields_list)
        elif op == "begins_with":
            tree["$and"].append({"$begins_with": {"field": field, "value": value}})
        else:
            raise ValueError(f"Unsupported operator: {op}")
    
    @staticmethod
    def _handle_eq_operator(tree, field, value):
        """Handle equality operator."""
        if isinstance(value, Sequence) and not isinstance(value, (str, bytes, dict)):
            tree["$and"].append({"$or": [{field: v} for v in value]})
        else:
            tree["$and"].append({field: value})
    
    @staticmethod
    def _handle_contains_operator(tree, field, value, fields_list):
        """Handle contains operator."""
        fl = fields_list or ([field] if field else [])
        tree["$and"].append({
            CONTAINS_OPERATOR: {
                "fields": fl,
                "value": value
            }
        })

class DynamoKeyConditionExpressionBuilder:
    def __init__(self, key_conditions: Dict[str, Any]):
        self.key_conditions = key_conditions

    def build(self) -> dict:
        """
        Serialize key_conditions into DynamoDB KeyConditionExpression string and
        attribute maps for low-level client.query.
        """
        serializer = TypeSerializer()
        expression_attribute_names = {}
        expression_attribute_values = {}
        parts = []
        for field, cond in self.key_conditions.items():
            name_ph = f"#{field}"
            value_ph = f":{field}"
            expression_attribute_names[name_ph] = field
            # support operator dict or direct equality
            if isinstance(cond, dict):
                op, v = next(iter(cond.items()))
                op = op.lstrip("$")
                if op == "eq":
                    expression_attribute_values[value_ph] = serializer.serialize(v)
                    parts.append(f"{name_ph} = {value_ph}")
                elif op in ("bw", "begins_with"):
                    expression_attribute_values[value_ph] = serializer.serialize(v)
                    parts.append(f"begins_with({name_ph}, {value_ph})")
                elif op == "gt":
                    expression_attribute_values[value_ph] = serializer.serialize(v)
                    parts.append(f"{name_ph} > {value_ph}")
                elif op == "lt":
                    expression_attribute_values[value_ph] = serializer.serialize(v)
                    parts.append(f"{name_ph} < {value_ph}")
                else:
                    raise ValueError(f"Unsupported key operator: {op}")
            else:
                expression_attribute_values[value_ph] = serializer.serialize(cond)
                parts.append(f"{name_ph} = {value_ph}")
        if not parts:
            raise ValueError("No key conditions provided")
        key_condition_expression = " AND ".join(parts)
        return {
            "KeyConditionExpression": key_condition_expression,
            "ExpressionAttributeNames": expression_attribute_names,
            "ExpressionAttributeValues": expression_attribute_values
        }
