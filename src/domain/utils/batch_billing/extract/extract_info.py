import json
import os

from domain.entities.customers.customer_names import CustomerNames
from domain.entities.customers.customers import Customers
from domain.entities.customers.customer_address_preference import CustomerAddressPreference
from domain.entities.catalogs.cat_claveunidad_sat import CatClaveunidadSat
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_invoice_operation_class import CatInvoiceOperationClass
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_payment_invoice import CatPaymentInvoice
from domain.entities.catalogs.cat_productos_servicios_sat import CatProductosServiciosSat
from domain.entities.catalogs.cat_series import CatSeries
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.cat_tiporelacion_sat import CatTiporelacionSat
from domain.entities.catalogs.cat_usocfdi_sat import CatUsocfdiSat
from domain.entities.companies.company import Company
from domain.entities.contracts.contracts import Contract
from domain.entities.customers.customer_address import CustomerAddress
from domain.entities.invoice.electronic_postmark import ElectronicPostmark

from domain.utils.validatium.src.loader import ConfigLoader
from domain.utils.validatium.src.validator import Validator

model_map = {
    "CustomerNames": CustomerNames,
    "Customers": Customers,
    "CustomerAddressPreference": CustomerAddressPreference,
    "CatClaveunidadSat": CatClaveunidadSat,
    "CatFormaPagoSat": CatFormaPagoSat,
    "CatInvoiceOperationClass": CatInvoiceOperationClass,
    "CatInvoiceSubTypes": CatInvoiceSubTypes,
    "CatInvoicingTypes": CatInvoicingTypes,
    "CatMetodoPagoSat": CatMetodoPagoSat,
    "CatMonedaSat": CatMonedaSat,
    "CatPaymentInvoice": CatPaymentInvoice,
    "CatProductosServiciosSat": CatProductosServiciosSat,
    "CatSeries": CatSeries,
    "CatTaxes": CatTaxes,
    "CatTiporelacionSat": CatTiporelacionSat,
    "CatUsocfdiSat": CatUsocfdiSat,
    "Company": Company,
    "Contract": Contract,
    "CustomerAddress": CustomerAddress,
    "ElectronicPostmark": ElectronicPostmark,
}

current_dir = os.path.dirname(os.path.abspath(__file__))
yaml_path = os.path.join(current_dir, '../config/validations.yaml')
validations_config = ConfigLoader.load_from_yaml(yaml_path)


def build_invoices(session, data, errors):
    if isinstance(data, str):
        data = json.loads(data)

    for invoice in data['invoice']:
        invoice_fixed_data = invoice['invoice_fixed_data']
        variables = {
            "tax_number_field": "tax_number",
            "tax_number_value": invoice['tax_number'],
            "cat_producto_servicio_field":'cat_producto_servicio',
            # "producto_servicio_value": invoice['invoice_details']['cat_producto_servicio_id'] ---

        }
        selected_validations = ['tax_number','product_service']


        processed_config = ConfigLoader.process_config(validations_config, variables, selected_validations)

        validator = Validator(processed_config, model_map)
        validation_errors, validated_data = validator.validate(variables, session)
        tax_number, tax_percentage, cat_tax_id = validated_data['tax_number']['value']

        invoice['IVA']=tax_percentage
        invoice['tax_number']=tax_number
        invoice['tax_value']=tax_number
        invoice['iva_cat_taxes_id']=cat_tax_id



    print(errors, 'errors')
    print(data, 'data')

    return errors, data
