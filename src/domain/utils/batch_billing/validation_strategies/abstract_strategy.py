from abc import ABC, abstractmethod

class ValidationStrategy(ABC):
    @abstractmethod
    def validate(self, invoice, session):
        pass

    def process_validation(self, variables, selected_validations, session, config, model_map):
        from domain.utils.validatium.src.loader import ConfigLoader
        from domain.utils.validatium.src.validator import Validator

        processed_config = ConfigLoader.process_config(config, variables, selected_validations)
        validator = Validator(processed_config, model_map)
        return validator.validate(variables, session)
