from sqlalchemy.sql import operators


class ValidationFactory:
    @staticmethod
    def create_validation(validation_config, variables):
        print(validation_config, 'validation_config')
        criteria = {}
        if 'search_criteria' in validation_config:
            for key, config in validation_config['search_criteria'].items():
                operator_func = getattr(operators, config['operator'])
                field_value = variables.get(config['field_value'].strip('{{ ').strip(' }}'), config['field_value'])
                print(f"Field value for {key}: {field_value}")  # Añadido para depurar
                criteria[key] = (operator_func, clean_record_value(field_value))
        joins = validation_config.get('joins', [])
        additional_criteria = validation_config.get('additional_criteria', {})

        # Depuración de criterios
        print(f"Creating validation for model: {validation_config['model']}")
        print(f"Search criteria: {criteria}")

        return {
            "model": validation_config['model'],
            "criteria": criteria,
            "joins": joins,
            "additional_criteria": additional_criteria,
            "required": validation_config.get('required', False),
            "selected_columns": validation_config.get('selected_columns', []),
            "distinct_results": validation_config.get('distinct_results', False)
        }


def clean_record_value(value):
    if isinstance(value, dict) and value.get('error'):
        return ""
    return value
