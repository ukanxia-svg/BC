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
from domain.utils.status_enums import FlatFee, Generico
from infrastructure.session_manager import SessionManager
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.repositories.invoice.invoice_request_repository import InvoiceRequestRepository
from result import Ok, Err
import os

@register_action("ds-multipac.electronic-document.answer.out")
def update_electronic_postmark(data, context):
    try:
        with SessionManager() as session_manager:
            request_id = context.get("request_id", "")
            logger.info(f"Event name: ds-multipac.electronic-document.answer.out -request_id: {request_id} - answer_data: {data}")
            user = os.environ["TOPIC"]
            if(data.get("tracking_folio") and data.get("electronic_postmark_id")):
                electronic_postmark_repository = ElectronicPostmarkRepository(session_manager)
                
                status_container = {"object_status_id": None}
                electronic_postmark_repository.electronic_postmark_update(
                    ElectronicPostmark(**data),
                    data.get("folio"),
                    user, 
                    status_container
                )
                data["object_status_id"] = str(status_container["object_status_id"])

                if data.get("error") is None:
                    contract_balance =  ContractRepository(session_manager)
                    if data.get("operation_type") == OperationType.BAJA.value:
                        if data.get("cat_document_type_id") == CatDocumentTypes.FACTURA.value:
                            contract_id = contract_balance.get_contracts_invoice_id(data.get("cfdi_id"))
                            if contract_id:
                                contract_balance.update_paid_billing_amount_contract(
                                                    {
                                                        "contract_id": (contract_id[0]),
                                                        "column": "invoiced_amount",
                                                        "new_amount":  contract_balance.billed_amount_contract(contract_id[0]),
                                                        "user": context.get("email")
                                                    }
                                                )
                            
                        elif data.get("cat_document_type_id") == CatDocumentTypes.NOTA_DE_CREDITO.value:
                            contract_id = contract_balance.get_contracts_credit_note_id(data.get("cfdi_id"))
                            if contract_id: 
                                contract_balance.update_paid_billing_amount_contract(
                                                    {
                                                        "contract_id": (contract_id[0]),
                                                        "column": "invoiced_amount",
                                                        "new_amount":  contract_balance.billed_amount_contract(contract_id[0]),
                                                        "user": context.get("email")
                                                    }
                                                )
                                
                                contract_balance.update_paid_billing_amount_contract(
                                                    {
                                                        "contract_id": contract_id[0],
                                                        "column": "paid_amount",
                                                        "new_amount":  contract_balance.paid_amount_contract(contract_id[0]),
                                                        "user": context.get("email")
                                                    }
                                                )

                                try:
                                    flat_fee_repository = FlatFeeRepository(FlatFees, session_manager)
                                    flat_fee_repository.update_flat_fee_and_invoice(contract_id[0])
                                except Exception as e:
                                    logger.error(f"Error updating flat fee and invoice status: {e}")
                                
                                try:
                                    orders_repository = OrdersRepository(Orders, session_manager)
                                    orders_repository.update_orders_and_other_incomes_details(data.get("cfdi_id"))
                                except Exception as e:
                                    logger.error(f"Error de actualizando en Orders, OrderDetails y other incomes: {e}")    

                return data_for_event_domain(data, session_manager)
            
            else:
                return Err(ErrorCode.MISSING_ARGUMENTS.value)
    except Exception as e:
        logger.error(f" Error: {e}, event: ds-multipac.electronic-document.answer.out")
        return Err(ErrorCode.INTERNAL_ERROR.value)
        
    
def data_for_event_domain(data, session_manager):
    try:
        electronic_postmark_id = data.get("electronic_postmark_id") if data.get("electronic_postmark_id") else None
        uuid_postmark = data.get("uuid_postmark") if data.get("uuid_postmark") else None
        cfdi_id = data.get("cfdi_id") if data.get("cfdi_id") else None

        invoice_repo = InvoiceRequestRepository(session=session_manager.session)
        logger.info(f"antes de invoice_data")
        invoice_data = invoice_repo.verify_invoice_id(cfdi_id)
        logger.info(f"invoice_data: {invoice_data}")

        if electronic_postmark_id != None and electronic_postmark_id != '' and uuid_postmark != None and uuid_postmark != '':           
            electronic_postmark_repository = ElectronicPostmarkRepository(session_manager)
            formatted_folio, error = electronic_postmark_repository.get_postmarked_document(electronic_postmark_id)

            if error is None or error == '' or uuid_postmark is None or uuid_postmark == '':
                logger.info(f"postmarked:{data}")
                if electronic_postmark_id:
                    object_status_id = data.get("object_status_id", "")              

                    data_to_send = ElectronicDocumentPostmarked(
                        electronic_postmark_id = data.get("electronic_postmark_id"),
                        document_name = data.get("document_name"),
                        folio = data.get("folio"),
                        serie = data.get("serie"),
                        document_type = data.get("serie"),
                        send_date = data.get("send_date"),
                        last_answer_date = data.get("last_answer_date"),
                        cfdi_id = data.get("cfdi_id"),
                        cat_document_type_id = data.get("cat_document_type_id"),
                        uuid_postmark = data.get("uuid_postmark"),
                        tracking_folio = data.get("tracking_folio"),
                        country = data.get("country"),
                        operation_type = data.get("operation_type"),
                        formatted_folio = formatted_folio['formatted_folio'],
                        object_status_id = object_status_id,
                        request_input_id = invoice_data if invoice_data else None
                )
                logger.info(f"Event name: billing-collect.postmarked.out -response :{data_to_send.model_dump()}")

                DOMAIN_EVENTS["ds-multipac.electronic-document.answer.out"][0]["data"] = (deep_type_to_string(data_to_send.model_dump()))
                return Ok("Postmark updated successfully")
            else:
                raise Exception(f"{ErrorCode.ERROR_MESSAGE_POSTMARK_STAMPED.value}")
        else:
            raise Exception(f"{ErrorCode.ERROR_MESSAGE_POSTMARK_STAMPED.value}")
    except Exception as e:
        logger.error(f"Event name: billing-collect.postmarked.out -error :{str(e)}")
        return Err(f"{ErrorCode.UNEXPECTED_ERROR.value}: {str(e)}")
