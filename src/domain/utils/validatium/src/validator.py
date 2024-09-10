from sqlalchemy.orm import aliased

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

    def validate_field(self, field_name, variables, session, errors, data, validation_config):
        if field_name=='cat_invoice_type':
            print(field_name)
        if field_name=='contrato':
            print(field_name)
        validation = ValidationFactory.create_validation(validation_config, variables)
        model = self.model_map[validation['model']]
        criteria = validation.get('criteria', {})
        query = session.query(model)
        alias_map = {model.__name__: model}

        for join in validation.get('joins', []):
            join_model_name = join[0]
            join_model = aliased(self.model_map[join_model_name])
            alias_map[join_model_name] = join_model
            join_condition = eval(join[1], {**self.model_map, **alias_map})
            query = self.add_join(query, join_model, join_condition)

        for attr, condition in criteria.items():
            query = query.filter(condition[0](getattr(model, attr), condition[1]))

        selected_columns = validation.get('selected_columns')
        if selected_columns:
            columns = []
            for column_str in selected_columns:
                model_name, column_name = column_str.split('.')
                columns.append(getattr(alias_map[model_name], column_name))
            query = query.with_entities(*columns)

        result = query.all() if validation.get('distinct_results') else query.first()

        if result:
            data[field_name] = {"value": result, "model": model.__name__}
        else:
            errors[field_name] = "Validation failed or no data found"

    def validate(self, variables, session):
        errors = {}
        data = {}
        for field_name, validation_config in self.validations_config['validations'].items():
            self.validate_field(field_name, variables, session, errors, data, validation_config)
        return errors, data

    def validate_and_update(self, record, session, data_to_update):
        errors, validated_data = self.validate(record, session)
        for field_name, validation_config in self.validations_config['validations'].items():
            target = validation_config.get('update_target')
            if target:
                if target not in data_to_update:
                    data_to_update[target] = {}
                for field_key, field_val in validation_config.get('update_fields', {}).items():
                    data_to_update[target][field_val] = validated_data.get(target, {}).get(field_val, None)
            else:
                data_to_update[field_name] = validated_data.get(field_name)
        return errors
