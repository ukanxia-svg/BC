import json

from domain.entities.catalogs.cat_claveunidad_sat import CatClaveunidadSat
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_invoice_operation_class import CatInvoiceOperationClass
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_meses_sat import CatMesesSat
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_payment_invoice import CatPaymentInvoice
from domain.entities.catalogs.cat_periodicidad_sat import CatPeriodicidadSat
from domain.entities.catalogs.cat_productos_servicios_sat import CatProductosServiciosSat
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.catalogs.cat_series import CatSeries
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.cat_tiporelacion_sat import CatTiporelacionSat
from domain.entities.catalogs.cat_usocfdi_sat import CatUsocfdiSat
from domain.entities.companies.company import Company
from domain.entities.contracts.contracts import Contract
from domain.entities.customers.customer_address import CustomerAddress
from domain.entities.customers.customer_address_preference import CustomerAddressPreference
from domain.entities.customers.customer_names import CustomerNames
from domain.entities.customers.customers import Customers
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.utils.batch_billing.extract.get_validator import get_validator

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
    "CatMesesSat": CatMesesSat,
    "CatPeriodicidadSat": CatPeriodicidadSat,
    "CatRegimenfiscalSat": CatRegimenfiscalSat,
}


def validate_invoice_detail(invoice_detail, session, errors):
    variables = {
        "producto_servicio_field": 'cat_producto_servicio_id',
        "producto_servicio_value": invoice_detail['cat_producto_servicio_id'],
        'claveunidad_sat_field': 'cat_claveunidad_sat_id',
        'clave_unidad_value': invoice_detail['cat_claveunidad_sat_id'],
    }
    selected_validations = ['product_service', 'clave_unidad']

    validator = get_validator(variables, selected_validations, model_map)
    validation_errors, validated_data = validator.validate(variables, session)

    if validation_errors:
        errors.append(validation_errors)
    else:
        producto_servicio_value, cat_producto_servicio_id, descripcion = validated_data['product_service']['value']
        invoice_detail['producto_servicio_value'] = producto_servicio_value
        invoice_detail['cat_producto_servicio_id'] = str(cat_producto_servicio_id)
        invoice_detail['producto_servicio_descripcion_value'] = descripcion

        cat_claveunidad_sat_id, claveunidad_sat = validated_data['clave_unidad']['value']
        invoice_detail['cat_claveunidad_sat_id'] = str(cat_claveunidad_sat_id)
        invoice_detail['clave_unidad_value'] = claveunidad_sat



def validate_invoice(invoice, session, errors):
    variables = {
        "ri_field": 'ri',
        "ri_value": invoice['company_id'],
        "short_name_field": 'customer_id',
        "short_name_value": invoice['invoice_fixed_data']["customer_id"],
        "zip_code_field": 'customer_address_id',
        'zip_code_value': invoice['invoice_fixed_data']['customer_address_id'],
        "tax_number_field": "cat_tax_id",
        "tax_number_value": invoice['IVA'],
        "metodo_pago_field": 'cat_metodopago_sat_id',
        "metodo_pago_value": invoice['cat_metodopago_sat_id'],
        "formapago_sat_field": "cat_formapago_sat_id",
        "forma_pago_value": invoice['cat_formapago_sat_id'],
        "cat_meses_sat_field": "cat_meses_sat_id",
        "cat_meses_sat_value": invoice['general_public']['cat_meses_sat_id'],
        "cat_periodicidad_sat_field": "cat_periodicidad_sat_id",
        "cat_periodicidad_sat_value": invoice['general_public']['cat_periodicidad_sat_id'],
        "usocfdi_sat_field": 'cat_usocfdi_sat_id',
        "usocfdi_sat_value": invoice['invoice_fixed_data']['cat_usocfdi_sat_id'],
        "moneda_field": 'cat_moneda_sat_id',
        "moneda_value": invoice['cat_moneda_sat_id'],
        "cat_regimenfiscal_sat_field": 'cat_regimenfiscal_sat_id',
        "cat_regimenfiscal_sat_value": invoice['invoice_fixed_data']['cat_regimenfiscal_sat_id'],
    }
    selected_validations = [
        'ri', 'customer_with_name_address', 'cp', 'tax_number', 'metodo_pago',
        'forma_pago', 'meses', 'periodicidad', 'usocfdi_sat', 'moneda', 'cat_regimenfiscal_sat'
    ]

    validator = get_validator(variables, selected_validations, model_map)
    validation_errors, validated_data = validator.validate(variables, session)

    if validation_errors:
        errors.append(validation_errors)
    else:
        tax_number, tax_percentage, cat_tax_id = validated_data['tax_number']['value']
        invoice['IVA'] = tax_percentage
        invoice['tax_number'] = tax_number
        invoice['tax_value'] = tax_number
        invoice['iva_cat_taxes_id'] = str(cat_tax_id)

        cat_formapago_sat_id, formapago_sat = validated_data['forma_pago']['value']
        invoice['forma_pago_value'] = formapago_sat
        invoice['cat_formapago_sat_id'] = str(cat_formapago_sat_id)

        state, street, neighborhood, outdoor_number, indoor_number, country, locality, borough, zip_code = \
            validated_data['cp']['value']
        invoice['invoice_fixed_data'].update({
            'state': state, 'street': street, 'neighborhood': neighborhood, 'outdoor_number': outdoor_number,
            'indoor_number': indoor_number, 'country': country, 'locality': locality, 'borough': borough,
            'city': locality, 'cp': zip_code
        })

        cat_meses_sat_id, meses_sat = validated_data['meses']['value']
        invoice['general_public'].update({
            'cat_meses_sat_id': str(cat_meses_sat_id),
            'meses_value': meses_sat
        })

        cat_periodicidad_sat_id, periodicidad_sat = validated_data['periodicidad']['value']
        invoice['general_public'].update({
            'cat_periodicidad_sat_id': str(cat_periodicidad_sat_id),
            'perioricidad_value': periodicidad_sat
        })

        cat_usocfdi_sat_id, usocfdi_sat = validated_data['usocfdi_sat']['value']
        invoice['invoice_fixed_data'].update({
            'usocfdi_sat': usocfdi_sat,
            'cat_usocfdi_sat_id': str(cat_usocfdi_sat_id)
        })

        cat_metodopago_sat_id, short_name = validated_data['metodo_pago']['value']
        invoice.update({
            'cat_metodopago_sat_id': str(cat_metodopago_sat_id),
            'metodo_pago_value': short_name
        })

        cat_moneda_sat_id, short_name = validated_data['moneda']['value']
        invoice.update({
            'cat_moneda_sat_id': str(cat_moneda_sat_id),
            'moneda_value': short_name
        })

        company_id = validated_data['ri']['value'][0]
        invoice.update({
            'company_id': str(company_id),
        })

        customer_name_id, customer_id, customer_address_id, name, rfc = validated_data['customer_with_name_address'][
            'value']
        invoice['invoice_fixed_data'].update({
            'customer_name_id': str(customer_name_id),
            'customer_id': str(customer_id),
            'customer_address_id': str(customer_address_id),
            'short_name': name,
            'rfc': rfc
        })

        cat_regimenfiscal_sat_id, regimenfiscal_sat = validated_data['cat_regimenfiscal_sat']['value']
        invoice['invoice_fixed_data'].update({
            'cat_regimenfiscal_sat_id': str(cat_regimenfiscal_sat_id),
            'regimen_fiscal_value': regimenfiscal_sat
        })


def build_invoices(session, invoice_request, errors):
    if isinstance(invoice_request, str):
        invoice_request = json.loads(invoice_request)

    for invoice in invoice_request.get('invoice', []):
        for invoice_detail in invoice.get('invoice_details', []):
            validate_invoice_detail(invoice_detail, session, errors)
        validate_invoice(invoice, session, errors)

    return errors, invoice_request
