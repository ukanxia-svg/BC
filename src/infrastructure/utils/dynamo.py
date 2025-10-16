from boto3.dynamodb.types import TypeDeserializer, TypeSerializer
from typing import Any, Dict
from datetime import datetime
from collections.abc import Sequence
from itertools import count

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
    _counter = count()  # Contador global para placeholders únicos
    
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

    def _process_and_operator(self, value, parse_func):
        sub = [parse_func(sub_expr) for sub_expr in value]
        return " AND ".join(sub) if len(sub) == 1 else f"({' AND '.join(sub)})"

    def _process_or_operator(self, value, parse_func):
        values = value if isinstance(value, list) else [value]
        sub = [parse_func(sub_expr) for sub_expr in values]
        return " OR ".join(sub) if len(sub) == 1 else f"({' OR '.join(sub)})"

    def _process_contains_operator(self, value, serializer):
        subparts = []
        value_placeholder = ":contains_value"
        for field in value["fields"]:
            name_placeholder = f"#{field}"
            self.expression_attribute_names[name_placeholder] = field
            subparts.append(f"contains({name_placeholder}, {value_placeholder})")
        self.expression_attribute_values[value_placeholder] = serializer.serialize(value["value"])
        return f"({' OR '.join(subparts)})"

    def _process_in_operator(self, field, values, serializer):
        name_placeholder = f"#{field}"
        self.expression_attribute_names[name_placeholder] = field
        in_placeholders = []
        for idx, v in enumerate(values):
            vp = f":{field}_in_{idx}"
            self.expression_attribute_values[vp] = serializer.serialize(v)
            in_placeholders.append(vp)
        return f"{name_placeholder} IN ({', '.join(in_placeholders)})"

    def _process_nested_in_operator(self, field_name, values, serializer):
        return self._process_in_operator(field_name, values, serializer)

    def _process_comparison_operator(self, value, operator, serializer):
        """Procesa operadores de comparación como <, >, <=, >="""
        if isinstance(value, dict):
            field = value.get("field")
            comparison_value = value.get("value")
        else:
            raise ValueError(f"Comparison operator expects dict with 'field' and 'value', got: {value}")
        
        name_placeholder = f"#{field}"
        value_placeholder = f":{field}_comp_{next(self._counter)}"
        self.expression_attribute_names[name_placeholder] = field
        self.expression_attribute_values[value_placeholder] = serializer.serialize(comparison_value)
        return f"{name_placeholder} {operator} {value_placeholder}"

    def _process_not_equal_operator(self, value, serializer):
        """Procesa el operador de no igual ($ne)"""
        if isinstance(value, dict):
            field = value.get("field")
            ne_value = value.get("value")
        else:
            raise ValueError(f"Not equal operator expects dict with 'field' and 'value', got: {value}")
        
        name_placeholder = f"#{field}"
        value_placeholder = f":{field}_ne_{next(self._counter)}"
        self.expression_attribute_names[name_placeholder] = field
        self.expression_attribute_values[value_placeholder] = serializer.serialize(ne_value)
        return f"{name_placeholder} <> {value_placeholder}"

    def _process_exists_operator(self, value, serializer):
        """Procesa el operador attribute_exists"""
        if isinstance(value, dict):
            field = value.get("field")
        elif isinstance(value, str):
            field = value
        else:
            raise ValueError(f"Exists operator expects dict with 'field' or string field name, got: {value}")
        
        name_placeholder = f"#{field}"
        self.expression_attribute_names[name_placeholder] = field
        return f"attribute_exists({name_placeholder})"

    def _process_not_exists_operator(self, value, serializer):
        """Procesa el operador attribute_not_exists"""
        if isinstance(value, dict):
            field = value.get("field")
        elif isinstance(value, str):
            field = value
        else:
            raise ValueError(f"Not exists operator expects dict with 'field' or string field name, got: {value}")
        
        name_placeholder = f"#{field}"
        self.expression_attribute_names[name_placeholder] = field
        return f"attribute_not_exists({name_placeholder})"

    def _process_nested_operators(self, field, operators_dict, serializer):
        """Procesa operadores anidados como {"field": {"$lt": "value"}}"""
        parts = []
        for operator, op_value in operators_dict.items():
            if operator == "$lt":
                parts.append(self._process_comparison_operator({"field": field, "value": op_value}, "<", serializer))
            elif operator == "$lte":
                parts.append(self._process_comparison_operator({"field": field, "value": op_value}, "<=", serializer))
            elif operator == "$gt":
                parts.append(self._process_comparison_operator({"field": field, "value": op_value}, ">", serializer))
            elif operator == "$gte":
                parts.append(self._process_comparison_operator({"field": field, "value": op_value}, ">=", serializer))
            elif operator == "$ne":
                parts.append(self._process_not_equal_operator({"field": field, "value": op_value}, serializer))
            elif operator == "$eq":
                # Para $eq usamos el método de igualdad existente
                name_placeholder = f"#{field}"
                value_placeholder = f":{field}_eq_{next(self._counter)}"
                self.expression_attribute_names[name_placeholder] = field
                self.expression_attribute_values[value_placeholder] = serializer.serialize(op_value)
                parts.append(f"{name_placeholder} = {value_placeholder}")
            elif operator == "$in":
                parts.append(self._process_in_operator(field, op_value, serializer))
            else:
                raise ValueError(f"Unsupported nested operator: {operator}")
        
        return " AND ".join(parts) if len(parts) > 1 else parts[0]

    def _process_equality_condition(self, key, value, serializer):
        name_placeholder = f"#{key}"
        value_placeholder = f":{key}_eq_{next(self._counter)}"
        self.expression_attribute_names[name_placeholder] = key
        self.expression_attribute_values[value_placeholder] = serializer.serialize(value)
        return f"{name_placeholder} = {value_placeholder}"

    def _parse_expression_item(self, key, value, serializer, parse_func):
        if key == "$and":
            return self._process_and_operator(value, parse_func)
        elif key == "$or":
            return self._process_or_operator(value, parse_func)
        elif key == "$contains":
            return self._process_contains_operator(value, serializer)
        elif key == "$in":
            field = value.get("field")
            values = value.get("values", [])
            return self._process_in_operator(field, values, serializer)
        elif key == "$lt":
            return self._process_comparison_operator(value, "<", serializer)
        elif key == "$lte":
            return self._process_comparison_operator(value, "<=", serializer)
        elif key == "$gt":
            return self._process_comparison_operator(value, ">", serializer)
        elif key == "$gte":
            return self._process_comparison_operator(value, ">=", serializer)
        elif key == "$ne":
            return self._process_not_equal_operator(value, serializer)
        elif key == "$exists":
            return self._process_exists_operator(value, serializer)
        elif key == "$not_exists":
            return self._process_not_exists_operator(value, serializer)
        elif isinstance(value, dict) and "$in" in value:
            values = value["$in"] or []
            return self._process_nested_in_operator(key, values, serializer)
        elif isinstance(value, dict):
            # Manejar operadores anidados como {"field": {"$lt": "value"}}
            return self._process_nested_operators(key, value, serializer)
        else:
            return self._process_equality_condition(key, value, serializer)

    def _serialize_filter_expression(self, expr):
        serializer = TypeSerializer()

        def parse(expr):
            if not isinstance(expr, dict):
                raise ValueError(f"Unsupported filter expression: {expr}")
            
            parts = []
            for key, value in expr.items():
                part = self._parse_expression_item(key, value, serializer, parse)
                parts.append(part)
            
            return " AND ".join(parts)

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
    def _process_logical_operator(key, val):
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
        return sub

    @staticmethod
    def _process_dict_filters(filters):
        parsed = {}
        for key, val in filters.items():
            if key in ("$or", "$and"):
                sub = DynamoFilterBuilder._process_logical_operator(key, val)
                parsed[key] = sub
                return parsed
            else:
                return {"$and": [{key: val}]}
        return parsed

    @staticmethod
    def _extract_filter_attributes(f):
        if isinstance(f, dict):
            return (
                f.get("operator"),
                f.get("field"),
                f.get("value"),
                f.get("fields")
            )
        elif hasattr(f, 'dict'):
            d = f.dict()
            return (
                d.get("operator"),
                d.get("field"),
                d.get("value"),
                d.get("fields")
            )
        else:
            return (
                getattr(f, 'operator', None),
                getattr(f, 'field', None),
                getattr(f, 'value', None),
                getattr(f, 'fields', None)
            )

    @staticmethod
    def _process_eq_operator(field, value):
        if isinstance(value, Sequence) and not isinstance(value, (str, bytes, dict)):
            return {"$or": [{field: v} for v in value]}
        else:
            return {field: value}

    @staticmethod
    def _process_ne_operator(field, value):
        return {"$ne": {field: value}}

    @staticmethod
    def _process_contains_operator(field, value, fields_list):
        fl = fields_list or ([field] if field else [])
        return {
            "$contains": {
                "fields": fl,
                "value": value
            }
        }

    @staticmethod
    def _process_begins_with_operator(field, value):
        return {
            "$begins_with": {
                "field": field,
                "value": value
            }
        }

    @staticmethod
    def _process_filter_operator(op, field, value, fields_list):
        if op == "eq":
            return DynamoFilterBuilder._process_eq_operator(field, value)
        elif op == "ne":
            return DynamoFilterBuilder._process_ne_operator(field, value)
        elif op == "contains":
            return DynamoFilterBuilder._process_contains_operator(field, value, fields_list)
        elif op == "begins_with":
            return DynamoFilterBuilder._process_begins_with_operator(field, value)
        else:
            raise ValueError(f"Unsupported operator: {op}")

    @staticmethod
    def _process_list_filters(filters):
        tree = {"$and": []}
        
        for f in filters:
            op, field, value, fields_list = DynamoFilterBuilder._extract_filter_attributes(f)
            filter_result = DynamoFilterBuilder._process_filter_operator(op, field, value, fields_list)
            tree["$and"].append(filter_result)
        
        return tree if tree["$and"] else {}

    @staticmethod
    def from_raw_filters(filters) -> dict:
        if not filters:
            return {}

        if isinstance(filters, dict):
            return DynamoFilterBuilder._process_dict_filters(filters)
        
        if isinstance(filters, list):
            return DynamoFilterBuilder._process_list_filters(filters)
        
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
