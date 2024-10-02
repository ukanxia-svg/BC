from .abstract_strategy import ValidationStrategy

class ProductServiceValidation(ValidationStrategy):
    def validate(self, invoice, session):
        for invoice_details in invoice['invoice_details']:
            variables = {
                "cat_producto_servicio_field": 'cat_producto_servicio',
                "cat_producto_servicio_value": invoice_details['cat_producto_servicio_id'],
            }
            selected_validations = ['product_service']
            validation_errors, validated_data = self.process_validation(variables, selected_validations, session)
            print(validated_data, 'validated_data')
        return validation_errors
