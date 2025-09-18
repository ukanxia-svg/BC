from boto3.dynamodb.types import TypeDeserializer, TypeSerializer
from typing import Any, Dict
from boto3.dynamodb.conditions import Key
from datetime import datetime
from collections.abc import Sequence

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
                parts = []

                for key, value in expr.items():
                    if key == "$and":
                        sub = [parse(sub_expr) for sub_expr in value]
                        parts.append(" AND ".join(sub) if len(sub) == 1 else f"({' AND '.join(sub)})")

                    elif key == "$or":
                        values = value if isinstance(value, list) else [value]
                        sub = [parse(sub_expr) for sub_expr in values]
                        parts.append(" OR ".join(sub) if len(sub) == 1 else f"({' OR '.join(sub)})")

                    elif key == "$contains":
                        subparts = []
                        value_placeholder = ":contains_value"
                        for field in value["fields"]:
                            name_placeholder = f"#{field}"
                            self.expression_attribute_names[name_placeholder] = field
                            subparts.append(f"contains({name_placeholder}, {value_placeholder})")
                        self.expression_attribute_values[value_placeholder] = serializer.serialize(value["value"])
                        parts.append(f"({' OR '.join(subparts)})")

                    elif key == "$in":
                        field = value.get("field")
                        values = value.get("values", [])
                        name_placeholder = f"#{field}"
                        self.expression_attribute_names[name_placeholder] = field
                        in_placeholders = []
                        for idx, v in enumerate(values):
                            vp = f":{field}_in_{idx}"
                            self.expression_attribute_values[vp] = serializer.serialize(v)
                            in_placeholders.append(vp)
                        parts.append(f"{name_placeholder} IN ({', '.join(in_placeholders)})")

                    elif isinstance(value, dict) and "$in" in value:
                        # handle nested $in operator for attribute equals any value in list
                        field_name = key
                        values = value["$in"] or []
                        name_placeholder = f"#{field_name}"
                        self.expression_attribute_names[name_placeholder] = field_name
                        in_placeholders = []
                        for idx, v in enumerate(values):
                            vp = f":{field_name}_in_{idx}"
                            self.expression_attribute_values[vp] = serializer.serialize(v)
                            in_placeholders.append(vp)
                        parts.append(f"{name_placeholder} IN ({', '.join(in_placeholders)})")
                    else:
                        name_placeholder = f"#{key}"
                        value_placeholder = f":{key}"
                        self.expression_attribute_names[name_placeholder] = key
                        self.expression_attribute_values[value_placeholder] = serializer.serialize(value)
                        parts.append(f"{name_placeholder} = {value_placeholder}")

                return " AND ".join(parts)

            raise ValueError(f"Unsupported filter expression: {expr}")

        return parse(expr)

    def _serialize_projection_expression(self):
        if self.projection_fields:
            self.projection_expression = ", ".join(f"#{f}" for f in self.projection_fields)
            for field in self.projection_fields:
                self.expression_attribute_names[f"#{field}"] = field

    def get_serialized_expression(self):
        result = {}

        # Solo incluir si hay nombres definidos
        if self.expression_attribute_names:
            result["ExpressionAttributeNames"] = self.expression_attribute_names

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
            parsed = {}

            for key, val in filters.items():
                if key in ("$or", "$and"):
                    sub = []

                    if isinstance(val, dict):
                        for k, v in val.items():
                            sub.append({
                                "$contains": {
                                    "fields": [k],
                                    "value": v
                                }
                            })

                    elif isinstance(val, list):
                        sub = [
                            DynamoFilterBuilder.from_raw_filters(subfilter)
                            for subfilter in val
                        ]
                    else:
                        raise ValueError(f"{key} expects dict or list")

                    parsed[key] = sub
                    return parsed

                else:
                    return {"$and": [{key: val}]}

        if isinstance(filters, list):
            tree = {"$and": []}

            for f in filters:
                if isinstance(f, dict):
                    op = f.get("operator")
                    field = f.get("field")
                    value = f.get("value")
                    fields_list = f.get("fields")

                elif hasattr(f, 'dict'):
                    d = f.dict()
                    op = d.get("operator")
                    field = d.get("field")
                    value = d.get("value")
                    fields_list = d.get("fields")

                else:
                    op = getattr(f, 'operator', None)
                    field = getattr(f, 'field', None)
                    value = getattr(f, 'value', None)
                    fields_list = getattr(f, 'fields', None)

                if op == "eq":
                    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, dict)):
                        tree["$and"].append({"$or": [{field: v} for v in value]})
                    else:
                        tree["$and"].append({field: value})

                elif op == "ne":
                    tree["$and"].append({"$ne": {field: value}})

                elif op == "contains":
                    fl = fields_list or ([field] if field else [])
                    tree["$and"].append({
                        "$contains": {
                            "fields": fl,
                            "value": value
                        }
                    })

                elif op == "begins_with":
                    tree["$and"].append({
                        "$begins_with": {
                            "field": field,
                            "value": value
                        }
                    })

                else:
                    raise ValueError(f"Unsupported operator: {op}")

            return tree if tree["$and"] else {}

        raise ValueError("Unsupported filter structure")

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
