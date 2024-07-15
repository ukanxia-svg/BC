import json
import os

from domain.entities.customers.customer_names import CustomerNames
from domain.entities.customers.customers import Customers
from domain.entities.customers.customer_address_preference import CustomerAddressPreference

from domain.utils.validatium.src.loader import ConfigLoader
from domain.utils.validatium.src.validator import Validator

model_map = {
    "CustomerNames": CustomerNames,
    "Customers": Customers,
    "CustomerAddressPreference": CustomerAddressPreference
}

current_dir = os.path.dirname(os.path.abspath(__file__))
yaml_path = os.path.join(current_dir, '../config/validations.yaml')
validations_config = ConfigLoader.load_from_yaml(yaml_path)

def build_invoices(session, data, errors):
    if isinstance(data, str):
        data = json.loads(data)

    data = [
        {
            "ID": "SERGIO",
            "RFC": "XAXX010101000"
        }
    ]

    for invoice in data:
        variables = {
            "criteria_field_name": "short_name",
            "criteria_field_variable": "ID",
            "additional_criteria_field_name": "rfc",
            "additional_criteria_field_variable": "RFC"
        }
        processed_config = ConfigLoader.process_config(validations_config, variables)
        validator = Validator(processed_config, model_map)

        validation_errors, validated_data = validator.validate(invoice, session)
        print(validation_errors, 'validation_errors')
        print(validated_data, 'validated_data')
        errors.extend(validation_errors)

        validator.validate_and_update(invoice, session, invoice)

    print(data, 'data')
    print(errors, 'errors')

    return errors, data
