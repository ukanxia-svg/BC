from venv import logger

from domain.entities.orders.orders import OrderDetails, Orders
from domain.repositories.orders.orders import OrdersRepository

from application.actions.custom_action import register_action
from application.events_manager import DOMAIN_EVENTS
from domain.entities.electronic_postmark.electronic_postmark_entities import ElectronicDocumentPostmarked
from domain.entities.invoice.flat_fee import FlatFees
from domain.repositories.Contract.contract import ContractRepository
from domain.repositories.electronic_postmark.electronic_postmark import ElectronicPostmarkRepository
from domain.repositories.flat_fees.flat_fee import FlatFeeRepository
from domain.utils.constants import CatDocumentTypes, ErrorCode, OperationType
from domain.utils.data_sanitization_utils import deep_type_to_string
from infrastructure.session_manager import SessionManager
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.repositories.invoice.invoice_request_repository import InvoiceRequestRepository
from domain.repositories.payment_supplement.payment_supplement import PaymentComplementRepository
from result import Ok, Err
import os

@register_action("ds-multipac.electronic-document.answer.out")
def update_electronic_postmark(data, context):
    """
    Actualiza electronic postmark y procesa contratos según el tipo de operación.
    """
    try:
        with SessionManager() as session_manager:
            request_id = context.get("request_id", "")
            logger.info(f"Event name: ds-multipac.electronic-document.answer.out -request_id: {request_id} - answer_data: {data}")
            
            # Validar argumentos requeridos
            if not _has_required_arguments(data):
                return Err(ErrorCode.MISSING_ARGUMENTS.value)
            
            # Actualizar postmark
            status_container = _update_postmark(data, session_manager)
            data["object_status_id"] = str(status_container["object_status_id"])

            document_type_id = data.get("cat_document_type_id", None)
            if document_type_id == CatDocumentTypes.COMPLEMENTO_DE_PAGO.value:
                logger.info("REP: Updating payment supplement with postmark data")
                payment_supplement_repository = PaymentComplementRepository(session_manager)
                payment_supplement_repository.update_payment_supplement_by_postmark(data, data.get())
            
            # Procesar contratos si no hay errores
            if _should_process_contracts(data):
                _process_contract_updates(data, context, session_manager)
            
            return data_for_event_domain(data, session_manager)
            
    except Exception as e:
        logger.error(f" Error: {e}, event: ds-multipac.electronic-document.answer.out")
        return Err(ErrorCode.INTERNAL_ERROR.value)
    
    
def _has_required_arguments(data):
    """Verifica que los argumentos requeridos estén presentes."""
    return data.get("tracking_folio") and data.get("electronic_postmark_id")

def _update_postmark(data, session_manager):
    """Actualiza el electronic postmark y retorna el status container."""
    electronic_postmark_repository = ElectronicPostmarkRepository(session_manager)
    user = os.environ["TOPIC"]
    
    status_container = {"object_status_id": None}
    electronic_postmark_repository.electronic_postmark_update(
        ElectronicPostmark(**data),
        data.get("folio"),
        user, 
        status_container
    )
    
    return status_container

def _should_process_contracts(data):
    """Determina si se deben procesar actualizaciones de contratos."""
    return (data.get("error") is None and 
            data.get("operation_type") == OperationType.BAJA.value)

def _process_contract_updates(data, context, session_manager):
    """Procesa las actualizaciones de contratos según el tipo de documento."""
    contract_repository = ContractRepository(session_manager)
    document_type = data.get("cat_document_type_id")
    
    if document_type == CatDocumentTypes.FACTURA.value:
        _process_invoice_contract_update(data, context, contract_repository)
    elif document_type == CatDocumentTypes.NOTA_DE_CREDITO.value:
        _process_credit_note_contract_update(data, context, contract_repository)

def _process_invoice_contract_update(data, context, contract_repository):
    """Procesa actualización de contrato para facturas."""
    contract_id = contract_repository.get_contracts_invoice_id(data.get("cfdi_id"))
    
    if not contract_id:
        return
    
    _update_contract_invoiced_amount(contract_id[0], context, contract_repository)

def _process_credit_note_contract_update(data, context, contract_repository):
    """Procesa actualización de contrato para notas de crédito."""
    contract_id = contract_repository.get_contracts_credit_note_id(data.get("cfdi_id"))
    
    if not contract_id:
        return
    
    # Actualizar tanto el monto facturado como el monto pagado
    _update_contract_invoiced_amount(contract_id[0], context, contract_repository)
    _update_contract_paid_amount(contract_id[0], context, contract_repository)

def _update_contract_invoiced_amount(contract_id, context, contract_repository):
    """Actualiza el monto facturado del contrato."""
    new_amount = contract_repository.billed_amount_contract(contract_id)
    update_data = {
        "contract_id": contract_id,
        "column": "invoiced_amount",
        "new_amount": new_amount,
        "user": context.get("email")
    }
    contract_repository.update_paid_billing_amount_contract(update_data)

def _update_contract_paid_amount(contract_id, context, contract_repository):
    """Actualiza el monto pagado del contrato."""
    new_amount = contract_repository.paid_amount_contract(contract_id)
    update_data = {
        "contract_id": contract_id,
        "column": "paid_amount",
        "new_amount": new_amount,
        "user": context.get("email")
    }
    contract_repository.update_paid_billing_amount_contract(update_data)
  
def data_for_event_domain(data, session_manager):
    """
    Prepara datos para eventos de dominio.
    """
    try:
        # Extraer y validar datos principales
        postmark_data = _extract_postmark_data(data)
        
        # Obtener datos de factura
        invoice_data = _get_invoice_data(postmark_data["cfdi_id"], session_manager)
        
        # Validar argumentos requeridos
        if not _has_valid_postmark_data(postmark_data):
            raise Exception(f"{ErrorCode.ERROR_MESSAGE_POSTMARK_STAMPED.value}")
        
        # Obtener documento timbrado
        formatted_folio, error = _get_postmarked_document(postmark_data["electronic_postmark_id"], session_manager)
        
        # Validar documento timbrado
        if not _is_postmarked_document_valid(error, postmark_data["uuid_postmark"]):
            raise Exception(f"{ErrorCode.ERROR_MESSAGE_POSTMARK_STAMPED.value}")
        
        # Crear y enviar evento de dominio
        return _create_and_send_domain_event(data, formatted_folio, invoice_data)
        
    except Exception as e:
        logger.error(f"Event name: billing-collect.postmarked.out -error :{str(e)}")
        return Err(f"{ErrorCode.UNEXPECTED_ERROR.value}: {str(e)}")

def _extract_postmark_data(data):
    """Extrae y valida los datos principales del postmark."""
    return {
        "electronic_postmark_id": data.get("electronic_postmark_id"),
        "uuid_postmark": data.get("uuid_postmark"), 
        "cfdi_id": data.get("cfdi_id")
    }

def _get_invoice_data(cfdi_id, session_manager):
    """Obtiene los datos de la factura."""
    invoice_repo = InvoiceRequestRepository(session=session_manager.session)
    logger.info(f"antes de invoice_data")
    invoice_data = invoice_repo.verify_invoice_id(cfdi_id)
    logger.info(f"invoice_data: {invoice_data}")
    return invoice_data

def _has_valid_postmark_data(postmark_data):
    """Valida que los datos del postmark sean válidos."""
    electronic_postmark_id = postmark_data["electronic_postmark_id"]
    uuid_postmark = postmark_data["uuid_postmark"]
    
    return (electronic_postmark_id is not None and 
            electronic_postmark_id != '' and 
            uuid_postmark is not None and 
            uuid_postmark != '')

def _get_postmarked_document(electronic_postmark_id, session_manager):
    """Obtiene el documento timbrado."""
    electronic_postmark_repository = ElectronicPostmarkRepository(session_manager)
    return electronic_postmark_repository.get_postmarked_document(electronic_postmark_id)

def _is_postmarked_document_valid(error, uuid_postmark):
    """Valida que el documento timbrado sea válido."""
    return (error is None or 
            error == '' or 
            uuid_postmark is None or 
            uuid_postmark == '')

def _create_and_send_domain_event(data, formatted_folio, invoice_data):
    """Crea y envía el evento de dominio."""
    logger.info(f"postmarked:{data}")
    
    object_status_id = data.get("object_status_id", "")
    
    data_to_send = _build_electronic_document_postmarked(data, formatted_folio, object_status_id, invoice_data)
    
    logger.info(f"Event name: billing-collect.postmarked.out -response :{data_to_send.model_dump()}")
    
    DOMAIN_EVENTS["ds-multipac.electronic-document.answer.out"][0]["data"] = (
        deep_type_to_string(data_to_send.model_dump())
    )
    
    return Ok("Postmark updated successfully")

def _build_electronic_document_postmarked(data, formatted_folio, object_status_id, invoice_data):
    """Construye el objeto ElectronicDocumentPostmarked."""
    return ElectronicDocumentPostmarked(
        electronic_postmark_id=data.get("electronic_postmark_id"),
        document_name=data.get("document_name"),
        folio=data.get("folio"),
        serie=data.get("serie"),
        document_type=data.get("serie"),
        send_date=data.get("send_date"),
        last_answer_date=data.get("last_answer_date"),
        cfdi_id=data.get("cfdi_id"),
        cat_document_type_id=data.get("cat_document_type_id"),
        uuid_postmark=data.get("uuid_postmark"),
        tracking_folio=data.get("tracking_folio"),
        country=data.get("country"),
        operation_type=data.get("operation_type"),
        formatted_folio=formatted_folio['formatted_folio'],
        object_status_id=object_status_id,
        request_input_id=invoice_data if invoice_data else None
    )
