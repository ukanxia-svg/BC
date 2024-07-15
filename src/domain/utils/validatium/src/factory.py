
from sqlalchemy.sql import operators


class ValidationFactory:
    @staticmethod
    def create_sql_criteria(criteria_config, record):
        criteria = {}
        for key, config in criteria_config.items():
            operator_func = getattr(operators, config['operator'])
            value = record.get(config['field']) if 'field' in config else config['value']
            criteria[key] = (operator_func, clean_record_value(value))
        return criteria

    @staticmethod
    def create_validation(validation_config, record):
        criteria = {}
        for key, config in validation_config['criteria'].items():
            operator_func = getattr(operators, config['operator'])
            value = record.get(config['field']) if 'field' in config else config['value']
            criteria[key] = (operator_func, clean_record_value(value))
        joins = validation_config.get('joins', [])
        additional_criteria = validation_config.get('additional_criteria', {})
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