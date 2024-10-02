from .abstract_strategy import ValidationStrategy

class TaxNumberValidation(ValidationStrategy):
    def validate(self, invoice, session):
        variables = {
            "tax_number_field": "tax_number",
            "tax_number_value": invoice['tax_number'],
        }
        selected_validations = ['tax_number']
        validation_errors, validated_data = self.process_validation(variables, selected_validations, session)
        print(validated_data, 'validated_data')
        return validation_errors
