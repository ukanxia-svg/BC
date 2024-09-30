from domain.utils.batch_billing.extract.validation_config import ValidationConfig
from domain.utils.validatium.src.loader import ConfigLoader
from domain.utils.validatium.src.validator import Validator

def get_validator(variables, selected_validations, model_map):
    config = ValidationConfig().config
    processed_config = ConfigLoader.process_config(config, variables, selected_validations)
    return Validator(processed_config, model_map)
