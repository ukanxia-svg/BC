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
from domain.entities.customers.customer_name_regimenfiscal import CustomerNameRegimenFiscal
from domain.entities.customers.customer_names import CustomerNames
from domain.entities.customers.customers import Customers
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.entities.invoice.invoice_cuenta_terceros import InvoiceCuentaTerceros
from domain.entities.invoice.subsidiary_invoice_types import SubsidiaryInvoiceTypes
from domain.utils.batch_billing.extract.get_validator import get_validator
from domain.utils.business_constants import Business_constants

model_map = {
    "SubsidiaryInvoiceTypes": SubsidiaryInvoiceTypes,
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
    "CustomerNameRegimenFiscal": CustomerNameRegimenFiscal,
    "CatRegimenfiscalSat": CatRegimenfiscalSat,
    "CatMesesSat": CatMesesSat,
    "CatPeriodicidadSat": CatPeriodicidadSat,
    "InvoiceCuentaTerceros": InvoiceCuentaTerceros
}


def validate_invoice_detail(invoice_detail, session, errors):
    variables = {
        "producto_servicio_field": 'cat_producto_servicio',
        "producto_servicio_value": invoice_detail['producto_servicio_value'],
        'claveunidad_sat_field': 'claveunidad_sat',
        'clave_unidad_value': invoice_detail['clave_unidad_value'],
    }

    selected_validations = ['product_service', 'clave_unidad']

    if invoice_detail.get('invoice_cuenta_terceros'):
        cuenta_terceros = invoice_detail['invoice_cuenta_terceros']
        rfc_terceros = cuenta_terceros.get('rfc')
        name_terceros = cuenta_terceros.get('name')
        cp_terceros = cuenta_terceros.get('cp')

        if rfc_terceros and name_terceros and cp_terceros:
            variables.update({
                "cat_regimenfiscal_sat_field": "regimenfiscal_sat",
                "cat_regimenfiscal_sat_value": cuenta_terceros["regimen_fiscal_tercero_value"],
            })
            selected_validations.append('cat_regimenfiscal_sat')
        else:
            errors.append({"warning": "Se omitió la validación de 'invoice_cuenta_terceros' por falta de datos."})
    else:
        errors.append({"warning": "Se omitió 'invoice_cuenta_terceros' porque no está presente en los detalles."})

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

        if 'cat_regimenfiscal_sat' in validated_data:
            cat_regimenfiscal_sat_id = validated_data['cat_regimenfiscal_sat']['value'][0]
            invoice_detail['invoice_cuenta_terceros']['cat_regimenfiscal_sat_id'] = str(cat_regimenfiscal_sat_id)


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
        "cat_invoice_subcategory_short_name_field": "short_name",
        "cat_invoice_subcategory_short_name_value": invoice["invoice_classification"]['cat_invoice_subcategory_id'],
        "cat_invoice_type_short_name_field": "short_name",
        "cat_invoice_type_short_name_value": 'NO',
        "cat_invoice_type_subsidiary_id_field": "subsidiary_id",
        "cat_invoice_type_subsidiary_id_value": "019055d0-7a3c-7972-87f3-b52706b4fc67",
        "cat_series_field": "short_name",
        "cat_series_value": invoice['serie_value'],
        "contrato_field": "short_name",
        "contrato_value": invoice["contracts"][0]["contract_id"] if invoice.get("contracts") else None,
        "cat_meses_sat_field": "meses_sat",
        "cat_meses_sat_value": invoice.get("general_public", {}).get("meses_value", None),
        "cat_periodicidad_sat_field": "periodicidad_sat",
        "cat_periodicidad_sat_value": invoice.get("general_public", {}).get("perioricidad_value", None),
        "related_document_id_value": invoice["related_cfdis"][0]["related_document_id"] if invoice.get(
            "related_cfdis") else None,
        "cat_tiporelacion_sat_field": "tiporelacion_sat",
        "cat_tiporelacion_sat_value": invoice["related_cfdis"][0]["cat_tiporelacion_sat_id"] if invoice.get(
            "related_cfdis") else None
    }

    selected_validations = [
        'customer_rfc_with_name_address',
        'tax_number', 'forma_pago', 'cp',
        'usocfdi_sat', 'metodo_pago', 'ri', 'moneda',
        'cat_payment_invoice', 'cat_invoice_type',
        'serie'
    ]

    # Si el RFC no es "público en general", el contrato es requerido
    if invoice_fixed_data["rfc"] != Business_constants.RFC_GENERAL_PUBLIC:
        selected_validations.append('contrato')
    # Si el RFC es "público en general", el contrato es opcional (solo se valida si está presente)
    elif invoice.get("contracts") and invoice["contracts"][0].get("contract_id"):
        selected_validations.append('contrato')

    # Validaciones adicionales en función de otros datos (público en general y relación de documentos)
    if invoice_fixed_data["rfc"] == Business_constants.RFC_GENERAL_PUBLIC:
        selected_validations.append('meses')
        selected_validations.append('periodicidad')

    if invoice.get("related_cfdis") and invoice["related_cfdis"][0].get("related_document_id") and invoice["related_cfdis"][0].get("cat_tiporelacion_sat_id"):
        selected_validations.append('tiporelacion')

    # Ejecutar el validador con las validaciones seleccionadas
    validator = get_validator(variables, selected_validations, model_map)
    validation_errors, validated_data = validator.validate(variables, session)

    if validation_errors:
        errors.append(validation_errors)
    else:
        # Si el contrato fue validado, actualizar el invoice con el contract_id
        if 'contrato' in validated_data:
            contract_id = validated_data['contrato']['value'].contract_id
            if contract_id:
                # Asegurarse de que la lista de contratos exista antes de actualizar
                if not invoice.get("contracts"):
                    invoice['contracts'] = [{}]  # Inicializar la lista si está vacía

                invoice['contracts'][0]['contract_id'] = contract_id

        # Actualizar el tipo de factura
        cat_invoice_type_id = validated_data['cat_invoice_type']['value'][0]
        if cat_invoice_type_id:
            invoice["invoice_classification"].update({
                'cat_invoice_type_id': cat_invoice_type_id
            })

        # Validaciones adicionales para los subtipos y clases
        selected_validations = [
            'cat_invoice_subcategory_id', 'cat_invoice_operation_class_id'
        ]

        validator = get_validator(variables, selected_validations, model_map)
        validation_errors_2, validated_data_2 = validator.validate(variables, session)

        if validation_errors_2:
            errors.append(validation_errors_2)
        else:
            cat_invoice_subcategory_id = validated_data_2['cat_invoice_subcategory_id']['value'][0]
            if cat_invoice_subcategory_id:
                invoice["invoice_classification"].update({
                    'cat_invoice_subcategory_id': cat_invoice_subcategory_id
                })
            cat_invoice_operation_class_id = validated_data_2['cat_invoice_operation_class_id']['value'][0]
            if cat_invoice_operation_class_id:
                invoice["invoice_classification"].update({
                    'cat_invoice_operation_class_id': cat_invoice_operation_class_id
                })

        # Continuar con las actualizaciones para IVA, forma de pago, etc.
        tax_number, tax_percentage, cat_tax_id = validated_data['tax_number']['value']
        if tax_number:
            invoice.update({
                'IVA': tax_number,
                'tax_number': tax_percentage,
                'tax_value': tax_number,
                'iva_cat_taxes_id': cat_tax_id
            })

        cat_formapago_sat_id, formapago_sat = validated_data['forma_pago']['value']
        if cat_formapago_sat_id:
            invoice.update({
                'forma_pago_value': formapago_sat,
                'cat_formapago_sat_id': cat_formapago_sat_id
            })

        short_name, cat_serie_id = validated_data['serie']['value']
        if short_name:
            invoice.update({
                'short_name': short_name,
                'cat_serie_id': cat_serie_id
            })

        state, street, neighborhood, outdoor_number, indoor_number, country, locality, borough, zip_code = \
            validated_data['cp']['value']
        if zip_code:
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
                'zip_code': zip_code
            })

        if invoice_fixed_data["rfc"] == Business_constants.RFC_GENERAL_PUBLIC:
            cat_meses_sat_id, meses_sat = validated_data['meses']['value']
            cat_periodicidad_sat_id, periodicidad_sat = validated_data['periodicidad']['value']
            if cat_meses_sat_id:
                invoice['general_public'].update({
                    "short_name":invoice_fixed_data['short_name'],
                    "cat_meses_sat_id": cat_meses_sat_id,
                    "meses_sat": meses_sat,
                    "cat_periodicidad_sat_id": cat_periodicidad_sat_id,
                    "periodicidad_sat": periodicidad_sat
                })

        cat_usocfdi_sat_id, usocfdi_sat = validated_data['usocfdi_sat']['value']
        if cat_usocfdi_sat_id:
            invoice['invoice_fixed_data'].update({
                'usocfdi_sat': usocfdi_sat,
                'cat_usocfdi_sat_id': cat_usocfdi_sat_id
            })

        cat_metodopago_sat_id, short_name = validated_data['metodo_pago']['value']
        if cat_metodopago_sat_id:
            invoice.update({
                'cat_metodopago_sat_id': cat_metodopago_sat_id,
                'metodo_pago_value': short_name
            })

        cat_moneda_sat_id, short_name = validated_data['moneda']['value']
        if cat_moneda_sat_id:
            invoice.update({
                'cat_moneda_sat_id': cat_moneda_sat_id,
                'moneda_value': short_name
            })

        company_id = validated_data['ri']['value'][0]
        if company_id:
            invoice.update({
                'company_id': company_id,
            })

        customer_name_id, customer_id, customer_address_id, name, cat_regimenfiscal_sat_id, regimenfiscal_sat = \
            validated_data['customer_rfc_with_name_address']['value']
        if customer_name_id:
            invoice['invoice_fixed_data'].update({
                'customer_name_id': customer_name_id,
                'customer_id': customer_id,
                'customer_address_id': customer_address_id,
                'name': name,
                'regimen_fiscal_value': regimenfiscal_sat,
                'cat_regimenfiscal_sat_id': cat_regimenfiscal_sat_id,
            })

        cat_payment_invoice_id = validated_data['cat_payment_invoice']['value'][0]
        if cat_payment_invoice_id:
            invoice["invoice_classification"].update({
                'cat_payment_invoice_id': cat_payment_invoice_id
            })

        if variables.get('related_document_id_value') and variables.get('cat_tiporelacion_sat_value'):
            cat_tiporelacion_sat_id = validated_data['tiporelacion']['value'][0]
            if cat_tiporelacion_sat_id:
                invoice["related_cfdis"][0].update({
                    'cat_tiporelacion_sat_id': cat_tiporelacion_sat_id
                })
            else:
                invoice["related_cfdis"] = []
        else:
            invoice["related_cfdis"] = []



def build_invoices(session, invoice_request, errors):
    if isinstance(invoice_request, str):
        invoice_request = json.loads(invoice_request)

    for invoice in invoice_request.get('invoice', []):
        for invoice_detail in invoice.get('invoice_details', []):
            validate_invoice_detail(invoice_detail, session, errors)

        validate_invoice(invoice, session, errors)

    return errors, invoice_request
