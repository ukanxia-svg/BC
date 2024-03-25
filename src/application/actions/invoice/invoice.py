import json
import pendulum
from decimal import Decimal
from uuid_extensions import uuid7
from result import Ok, Err
from domain.utils.constants import TZ, ErrorCode
from domain.utils.business_constants import Business_constants
from domain.entities.invoice.invoice_classification import InvoiceClassification
from domain.utils.constants import TZ, Information
from domain.utils.replace_to_str import replace_to_str
from domain.utils.validation_data import validation_data, validate_cuenta_terceros, validate_invoice_classification
from infrastructure.session_manager import SessionManager
from domain.repositories.invoice.invoice_repository import InvoiceRepository
from domain.entities.invoice.invoices import Invoices
from domain.entities.invoice.invoice_details import InvoiceDetails
from domain.entities.invoice.invoice_fix_data import InvoiceFixData
from domain.entities.invoice.general_public import GeneralPublic
from domain.entities.invoice.invoice_cuenta_terceros import InvoiceCuentaTerceros
from application.actions.custom_action import register_action
from domain.entities.filter import FilterBilling

USER_ACTIONS = "MJTH"

@register_action("billing-collect-invoice-create-in")
def invoice_created(data, context):

    with SessionManager() as session_manager:
        repository = InvoiceRepository(Invoices, session_manager)

        for global_invoice in data.get("invoice"):
            data_invoice = Invoices(**global_invoice)
            data_invoice_fixed = InvoiceFixData(**global_invoice.get("invoice_fixed_data"))
            general_public_info = global_invoice.get("general_public")  
            data_invoice_details = global_invoice.get("invoice_details")
            data_invoice_classification = InvoiceClassification(**global_invoice.get("invoice_classification"))
            data_general_public = None
            
            try:
                data_invoice.customer_id = data_invoice_fixed.customer_id
                data_invoice.date_invoice = pendulum.now(tz=TZ)
                data_invoice.date_create = pendulum.now(tz=TZ)
                data_invoice.date_upgrade = pendulum.now(tz=TZ)
                data_invoice.is_electronic = True
                data_invoice.created_by = USER_ACTIONS
                data_invoice.updated_by = USER_ACTIONS

                subtotal = Decimal(0.0)
                total = Decimal(0.0)
                iva = Decimal(0.0)
                tasa_iva = global_invoice.get("IVA")
                tasa_iva = float(tasa_iva)

                if data_invoice_details:
                    if invoices_details_insert(data_invoice_details, data_invoice.invoice_id, repository):
                        for details in data_invoice_details:
                            detail_quantity = details.get("quantity")
                            detail_unit_price = details.get("unit_price")
                            detail_subtotal = Decimal(detail_quantity) * Decimal(detail_unit_price)
                            subtotal += detail_subtotal
                iva = float(subtotal) * tasa_iva
                total = float(iva) + float(tasa_iva)
                data_invoice.subtotal = str(float(subtotal))
                data_invoice.total = str(float(total))
                data_invoice.iva_amount = str(float(iva))
                repository.insert(data_invoice)
                
                data_invoice_fixed.created_by = USER_ACTIONS
                data_invoice_fixed.updated_by = USER_ACTIONS
                data_invoice_fixed.invoice_fixed_data_id = uuid7()
                data_invoice_fixed.invoice_id = data_invoice.invoice_id
                repository.insert(data_invoice_fixed)

                if data_invoice_fixed.rfc == Business_constants.RFC_GENERAL_PUBLIC and general_public_info: 
                    attribute_list = ["year"]
                    if validation_data(attribute_list, general_public_info) == False:
                        return Err(f"Missing attribute: {str(attribute_list)}")
                    data_general_public = GeneralPublic(**general_public_info)
                if data_general_public:
                    data_general_public.document_id = data_invoice.invoice_id
                    data_general_public.created_by = USER_ACTIONS
                    data_general_public.updated_by = USER_ACTIONS
                    repository.insert(data_general_public)

                if data_invoice_classification:
                    invoice_classification_insert(data_invoice_classification, data_invoice.invoice_id, repository)

                return Ok("invoice created successful")
            except Exception as e:
                return Err(f"Unexpected error: {str(e)}")

def invoices_details_insert(data, invoice_id, repository):
    try:

        for details in data:
            quantity = details.get("quantity")
            unit_price = details.get("unit_price")
            subtotal = float(quantity) * float(unit_price)
            iva = float(subtotal)
            total = float(subtotal) + float(iva)

            detail = InvoiceDetails(
                created_by=USER_ACTIONS,
                updated_by=USER_ACTIONS,
                invoice_id=invoice_id,
                invoice_detail_id=uuid7(),
                numero_identificacion=1,
                quantity=quantity,
                unit_price=unit_price,
                subtotal=subtotal,
                total=total,
                cat_claveunidad_sat_id=details.get("cat_claveunidad_sat_id"),
                cat_producto_servicio_id=details.get("cat_producto_servicio_id"),
                description=details.get("description"),
                cuenta_predial_numero=details.get("cuenta_predial_numero"),
                objeto_impuesto=details.get("objeto_impuesto"),
            )
            repository.insert(detail)

            a_cuenta_terceros = details.get("invoice_cuenta_terceros")

            if a_cuenta_terceros:
                invoice_cuenta_terceros(a_cuenta_terceros, invoice_id,detail.invoice_detail_id, repository)

        return Ok(True)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")

def invoice_classification_insert(data, invoice_id, repository):
    try:
        if validate_invoice_classification(data):
            data.invoice_classification_id = uuid7()
            data.invoice_id = invoice_id
            data.created_by = USER_ACTIONS
            data.updated_by = USER_ACTIONS
            repository.insert(data)
        return Ok(True)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")

def invoice_cuenta_terceros(data, invoice_id, invoice_detail_id, repository):

    try:
        if validate_cuenta_terceros(data):
            cuenta_tercero = InvoiceCuentaTerceros(**data)
            
            cuenta_tercero.invoice_id= invoice_id
            cuenta_tercero.invoice_detail_id=invoice_detail_id
            cuenta_tercero.invoice_cuenta_terceros_id= uuid7()
            cuenta_tercero.created_by= USER_ACTIONS
            cuenta_tercero.updated_by= USER_ACTIONS

            repository.insert(cuenta_tercero)

        return Ok(True)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")

@register_action("billing-collect-invoice-list-in")
def invoices_list(data, context):
    try:
        with SessionManager() as session_manager:
            repository = InvoiceRepository(Invoices, session_manager)
            
            if(data != None and len(data) > 0):
                filter = FilterBilling(**data)

                results = repository.get_invoices_by_status(filter)

                formatted_results = [item.model.dump() for item in results]
            else:
                results = repository.get_invoices_base_all()

                formatted_results = [
                    replace_to_str(
                        {column: getattr(result, column) for column in result._fields}
                    )
                    for result in results
                ]

        return Ok(formatted_results)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")

@register_action("billing-collect-invoice-detail-list-in")
def invoice_detail_list_by_invoice_id(data, context):
    invoice_id = 0
    for item in data.get("invoice"):
        invoice_id = item.get("invoice_id")
    try:        
        with SessionManager() as session_manager:
            repository = InvoiceRepository(InvoiceDetails, session_manager)
            results =  repository.get_invoice_detail_by_invoice_id(invoice_id)

                formatted_results = [
                    replace_to_str(
                        {column: getattr(result, column) for column in result._fields}
                    )
                    for result in results
                ]

        return Ok(formatted_results)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")

@register_action("billing-collect-invoice-detail-list-in")
def invoice_detail_list_by_invoice_id(data, context):
    invoice_id = 0
    for item in data.get("invoice"):
        invoice_id = item.get("invoice_id")
    try:        
        with SessionManager() as session_manager:
            repository = InvoiceRepository(InvoiceDetails, session_manager)
            results =  repository.get_invoice_detail_by_invoice_id(invoice_id)

            formatted_results = [
                replace_to_str(
                    {column: getattr(result, column) for column in result._fields}
                )
                for result in results
            ]
        return Ok(formatted_results)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")



@register_action("billing-collect-get-object-status-ids-in")
def get_object_status_ids(context):
    try:
        with SessionManager() as session_manager:
            repository = InvoiceRepository(Invoices, session_manager)

            results = repository.get_object_status_ids()

            formatted_results = [item.model.dump() for item in results]

            return Ok(formatted_results)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")