from sqlalchemy.sql import operators
from sqlalchemy.orm import aliased
from sqlalchemy import text, column
from domain.utils.validatium.src.factory import ValidationFactory

class Validator:
    def __init__(self, validations_config, model_map):
        self.validations_config = validations_config
        self.model_map = model_map

    def add_join(self, query, join_model, condition, is_outer=False):
        if is_outer:
            query = query.outerjoin(join_model, condition)
        else:
            query = query.join(join_model, condition)
        return query

    def validate_field(self, field_name, record, session, errors, data, validation_config):
        validation = ValidationFactory.create_validation(validation_config, record)
        model = self.model_map[validation['model']]
        criteria = validation['criteria']

        query = session.query(model)
        alias_map = {model.__name__: model}

        for join in validation['joins']:
            join_model_name = join[0]
            join_model = aliased(self.model_map[join_model_name])
            alias_map[join_model_name] = join_model
            join_condition = eval(join[1], {**self.model_map, **alias_map})
            query = self.add_join(query, join_model, join_condition)

        for attr, condition in criteria.items():
            query = query.filter(condition[0](getattr(model, attr), condition[1]))

        if 'additional_criteria' in validation:
            for additional_model_name, additional_criteria in validation['additional_criteria']['model'].items():
                additional_model = alias_map.get(additional_model_name, self.model_map[additional_model_name])
                for attr, condition in additional_criteria['criteria'].items():
                    operator_func = getattr(operators, condition['operator'])
                    value = record.get(condition['field'])
                    if value is not None:
                        query = query.filter(operator_func(getattr(additional_model, attr), value))

        if validation.get('distinct_results'):
            query = query.distinct()

        if validation.get('selected_columns'):
            selected_columns = [getattr(alias_map.get(col.split('.')[0], model), col.split('.')[1]) for col in validation['selected_columns']]
            query = query.with_entities(*selected_columns)

        try:
            result = query.all() if validation['distinct_results'] else query.first()
        except Exception as e:
            errors[field_name] = f"Error executing query: {e}"
            return

        if not result and validation['required']:
            errors[field_name] = "Required field not found."
        else:
            if 'update_target' in validation:
                target = validation['update_target']
                if target not in data:
                    data[target] = {}
                for idx, (field_key, field_val) in enumerate(validation['update_fields'].items()):
                    data[target][field_val] = result[idx] if result else None
            else:
                data[field_name] = result

    def validate(self, record, session):
        errors = {}
        data = {}
        for field_name, validation_config in self.validations_config['validations'].items():
            self.validate_field(field_name, record, session, errors, data, validation_config)
        return errors, data

    def validate_and_update(self, record, session, data_to_update):
        errors, validated_data = self.validate(record, session)
        for field_name, validation_config in self.validations_config['validations'].items():
            target = validation_config.get('update_target')
            if target:
                if target not in data_to_update:
                    data_to_update[target] = {}
                for field_key, field_val in validation_config['update_fields'].items():
                    data_to_update[target][field_val] = validated_data.get(target, {}).get(field_val, None)
            else:
                data_to_update[field_name] = validated_data.get(field_name)
        return errors
