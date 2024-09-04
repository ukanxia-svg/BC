import json

from domain.entities.catalogs.cat_claveunidad_sat import CatClaveunidadSat
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_invoice_operation_class import CatInvoiceOperationClass
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_payment_invoice import CatPaymentInvoice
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
from domain.entities.customers.customer_name_regimenfiscal import CustomerNameRegimenFiscal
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
    "CustomerNameRegimenFiscal":CustomerNameRegimenFiscal,
    "CatRegimenfiscalSat":CatRegimenfiscalSat
}


def validate_invoice_detail(invoice_detail, session, errors):
    variables = {
        "producto_servicio_field": 'cat_producto_servicio',
        "producto_servicio_value": invoice_detail['producto_servicio_value'],
        'claveunidad_sat_field': 'claveunidad_sat',
        'clave_unidad_value': invoice_detail['clave_unidad_value'],
    }
    selected_validations = ['product_service', 'clave_unidad']

    validator = get_validator(variables, selected_validations, model_map)
    validation_errors, validated_data = validator.validate(variables, session)

    if validation_errors:
        errors.append(validation_errors)
    else:
        producto_servicio_value, cat_producto_servicio_id, descripcion = validated_data['product_service']['value']
        invoice_detail['producto_servicio_value'] = producto_servicio_value
        invoice_detail['cat_producto_servicio_id'] = cat_producto_servicio_id
        invoice_detail['producto_servicio_descripcion_value'] = descripcion

        cat_claveunidad_sat_id, claveunidad_sat = validated_data['clave_unidad']['value']
        invoice_detail['cat_claveunidad_sat_id'] = cat_claveunidad_sat_id
        invoice_detail['claveunidad_sat'] = claveunidad_sat


def validate_invoice(invoice, session, errors):
    invoice_fixed_data = invoice['invoice_fixed_data']
    variables = {
        "tax_number_field": "tax_number",
        "tax_number_value": invoice['tax_number'],
        "formapago_sat_field": "formapago_sat",
        "forma_pago_value": invoice['forma_pago_value'],
        "zip_code_field": 'zip_code',
        'zip_code_value': invoice['invoice_fixed_data']['cp'],
        "usocfdi_sat_field": 'usocfdi_sat',
        "usocfdi_sat_value": invoice['invoice_fixed_data']['usocfdi_sat'],
        "metodo_pago_field": 'short_name',
        "metodo_pago_value": invoice['metodo_pago_value'],
        "ri_field": 'ri',
        "ri_value": invoice['company_id'],
        "moneda_field": 'short_name',
        "moneda_value": invoice['moneda_value'],
        "short_name_field": 'short_name',
        "short_name_value": invoice['invoice_fixed_data']["short_name"],
        "rfc_field_name": "rfc",
        "rfc_field_value": invoice_fixed_data["rfc"],
        "cat_payment_invoice_field": "name",
        "cat_payment_invoice_value": invoice["invoice_classification"]['cat_payment_invoice_id'],
        "cat_invoice_operation_class_id_field": "short_name",
        "cat_invoice_operation_class_id_value": invoice["invoice_classification"]['cat_invoice_operation_class_id'],
        "cat_invoice_subcategory_id_field": "short_name",
        "cat_invoice_subcategory_id_value": invoice["invoice_classification"]['cat_invoice_subcategory_id'],
        "cat_invoice_type_id_field": "short_name",
        "cat_invoice_type_id_value": invoice["invoice_classification"]['cat_invoice_type_id'],
        "cat_series_field":"short_name",
        "cat_series_value":invoice['serie_value']

    }
    selected_validations = [
        'customer_rfc_with_name_address',
        'tax_number', 'forma_pago', 'cp',
        'usocfdi_sat', 'metodo_pago', 'ri', 'moneda',
        'cat_payment_invoice','cat_invoice_type',
        'cat_invoice_subcategory_id','cat_invoice_operation_class_id','serie'

    ]

    validator = get_validator(variables, selected_validations, model_map)
    validation_errors, validated_data = validator.validate(variables, session)

    if validation_errors:
        errors.append(validation_errors)
    else:

        tax_number, tax_percentage, cat_tax_id = validated_data['tax_number']['value']
        invoice['IVA'] = tax_number
        invoice['tax_number'] = tax_percentage
        invoice['tax_value'] = tax_number
        invoice['iva_cat_taxes_id'] = cat_tax_id

        cat_formapago_sat_id, formapago_sat = validated_data['forma_pago']['value']
        invoice['forma_pago_value'] = formapago_sat
        invoice['cat_formapago_sat_id'] = cat_formapago_sat_id

        short_name, cat_serie_id = validated_data['serie']['value']
        invoice['short_name'] = short_name
        invoice['cat_serie_id'] = cat_serie_id

        state, street, neighborhood, outdoor_number, indoor_number, country, locality, borough,zip_code = validated_data['cp'][
            'value']
        invoice['invoice_fixed_data'].update({
            'state': state,
            'street': street,
            'neighborhood': neighborhood,
            'outdoor_number': outdoor_number,
            'indoor_number': indoor_number,
            'country': country,
            'locality': locality,
            'borough': borough,
            'city': locality,
            'zip_code':zip_code
        })

        cat_usocfdi_sat_id, usocfdi_sat = validated_data['usocfdi_sat']['value']
        invoice['invoice_fixed_data'].update({
            'usocfdi_sat': usocfdi_sat,
            'cat_usocfdi_sat_id': cat_usocfdi_sat_id
        })

        cat_metodopago_sat_id, short_name = validated_data['metodo_pago']['value']
        invoice.update({
            'cat_metodopago_sat_id': cat_metodopago_sat_id,
            'metodo_pago_value': short_name
        })

        cat_moneda_sat_id, short_name = validated_data['moneda']['value']
        invoice.update({
            'cat_moneda_sat_id': cat_moneda_sat_id,
            'moneda_value': short_name
        })

        company_id = validated_data['ri']['value'][0]
        invoice.update({
            'company_id': company_id,
        })

        customer_name_id, customer_id, customer_address_id, name,cat_regimenfiscal_sat_id,regimenfiscal_sat = validated_data['customer_rfc_with_name_address'][
            'value']
        invoice['invoice_fixed_data'].update({
            'customer_name_id': customer_name_id,
            'customer_id': customer_id,
            'customer_address_id': customer_address_id,
            'name': name,
            'regimen_fiscal_value':regimenfiscal_sat,
            'cat_regimenfiscal_sat_id':cat_regimenfiscal_sat_id,
        })


        cat_payment_invoice_id = validated_data['cat_payment_invoice']['value'][0]
        cat_invoice_type_id = validated_data['cat_invoice_type']['value'][0]
        cat_invoice_subcategory_id = validated_data['cat_invoice_subcategory_id']['value'][0]
        cat_invoice_operation_class_id = validated_data['cat_invoice_operation_class_id']['value'][0]
        invoice["invoice_classification"].update({
            'cat_payment_invoice_id': cat_payment_invoice_id,
            'cat_invoice_type_id':cat_invoice_type_id,
            'cat_invoice_subcategory_id':cat_invoice_subcategory_id,
            'cat_invoice_operation_class_id':cat_invoice_operation_class_id
        })


def build_invoices(session, invoice_request, errors):
    if isinstance(invoice_request, str):
        invoice_request = json.loads(invoice_request)

    for invoice in invoice_request.get('invoice', []):
        for invoice_detail in invoice.get('invoice_details', []):
            validate_invoice_detail(invoice_detail, session, errors)

        validate_invoice(invoice, session, errors)

    return errors, invoice_request
