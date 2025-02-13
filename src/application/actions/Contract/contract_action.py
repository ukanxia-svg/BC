from enum import Enum
import logging
from sqlalchemy.exc import IntegrityError
from domain.entities.contracts.balances_contracts import BalancesContracts
from domain.utils.constants import ErrorCode

import pendulum
from result import Err, Ok
from application.actions.custom_action import register_action
from domain.entities.contracts.contracts import Contract
from domain.entities.filter import FilterContract
from domain.entities.promissory_note.promissory_notes import PromissoryNote
from domain.repositories.Contract.contract import ContractRepository
from domain.repositories.Contract.filtered_contract_repository import FilteredContractRepository
from domain.repositories.Contract.contracts_invoice_repository import ContractsInvoiceRepository
from domain.repositories.promissory_note.promissorynotes_repository import PromissoryNoteRepository
from domain.utils.constants import TZ, ErrorCode
from domain.utils.data_sanitization_utils import deep_type_to_string
from infrastructure.session_manager import SessionManager
from domain.entities.contracts.contracts import Contract
from domain.entities.contracts.contracts_invoice import ContractsInvoice
from domain.entities.filter import FilterContractsByCompanyClientYear
from domain.entities.filter import FilterContractsByContractId
from domain.entities.filter import FilterInvoicesByContractId
from uuid_extensions import uuid7
from application.events_manager import DOMAIN_EVENTS



logger = logging.getLogger(__name__)

@register_action("billing-collect.contract-by-id.search.in")
def search_contract_by_Id_action(_filterContract, context): 

    filters = FilterContract(**_filterContract)

    with SessionManager() as session_manager:
        contract_repo = ContractRepository(session_manager)
        search_results = contract_repo.search_contract(filters) 

        return Ok(deep_type_to_string(search_results))


@register_action("billing-collect.contracts-balance.search.in")
def search_contract_and_balance_get_list_action(_filterContract, context):

    filters = FilterContract(**_filterContract)

    with SessionManager() as session_manager:
        contract_repo = ContractRepository(session_manager)

        search_results = contract_repo.search_contracts_and_balance(filters)

        return Ok(deep_type_to_string(search_results))


@register_action("billing-collect.contracts-by-company-client-year.list.in")
def get_contracts_by_company_client_year(data, context):
    try:
        with SessionManager() as session_manager:
            repository = FilteredContractRepository(Contract, session_manager)
            filter = FilterContractsByCompanyClientYear(**data) 
            results = repository.get_contracts_by_company_client_year(filter)
            return Ok(results)
        
        
    except IntegrityError as e:
        logger.error(f"Data integrity error: {e}", stack_info=True, exc_info=True)
        return Err(ErrorCode.ERROR_INTEGRITY.value)
    

@register_action("billing-collect.invoices-by-contract-id.list.in")
def get_invoices_by_contract_id(data, context):
    try:
        contract_id = data.get("contract_id")
        if not contract_id:
            return Err("Missing contract_id")

        with SessionManager() as session_manager:
            repository = FilteredContractRepository(Contract, session_manager)
            filter = FilterInvoicesByContractId(contract_id=contract_id)
            raw_contract_id = filter.contract_id
            if raw_contract_id == 'sin_contrato':
                filter_data = FilterContractsByCompanyClientYear(**data)
                results = repository.get_invoices_by_contract_id(raw_contract_id, filter=filter_data)
            else:
                results = repository.get_invoices_by_contract_id(raw_contract_id)
            return Ok(results)
  
    except IntegrityError as e:
        logger.error(f"Data integrity error: {e}", stack_info=True, exc_info=True)
        return Err(ErrorCode.ERROR_INTEGRITY.value)

    

@register_action("billing-collect.contracts-invoice-by-invoice-id.list.in")
def get_invoices_by_contract_id(data,context):
    with SessionManager() as session_manager:
        contracts_invoice_repository = ContractsInvoiceRepository(ContractsInvoice, session_manager)
        invoices = contracts_invoice_repository.get_contracts_invoices()
        return Ok(invoices)
    

@register_action("billing-collect.available-balance-by-contract.search.in")
def get_available_balance(data, context):    
    contract_id_str = data.get('contract_id')
    
    if contract_id_str is None:
        return Ok(0) 
    
    with SessionManager() as session_manager:
        contracts_invoice_repository = ContractRepository(session_manager)
        filter = FilterContractsByContractId(contract_id=contract_id_str)
        balance = contracts_invoice_repository.get_available_balance_by_contract(filter)
        return Ok(balance)
    

@register_action("billing-collect.contracts-changes.update.in")
def update_contract_id(data, context):
    with SessionManager() as session_manager:
        contracts_invoice_repository = ContractsInvoiceRepository(ContractsInvoice, session_manager)
        
        contract_origin = data.get('contract_origin')
        contract_destiny = data.get('contract_destiny')
        invoices = data.get('invoices', [])
        clientSelected = data.get('clientSelected')
        clientDestination = data.get('clientDestination')
        accountSelected = data.get('accountSelected')
        accountDestination = data.get('accountDestination')


        invoice_ids = [invoice['invoice_id'] for invoice in invoices]

        try:
            result = contracts_invoice_repository.delete_and_reinsert_invoices(
                invoice_ids, contract_origin, contract_destiny, 
                clientSelected, clientDestination, 
                accountSelected, accountDestination
            )

            if result is None:
                return Err('Origin and destination RFC do not match.x')
            if result is True and contract_origin == 'sin_contrato':

                data['contract_origin'] = None
                DOMAIN_EVENTS["billing-collect.contracts-changes.update.in"][0]["data"] = (deep_type_to_string(data))
                
            if result is True and contract_origin != 'sin_contrato':
                DOMAIN_EVENTS["billing-collect.contracts-changes.update.in"][0]["data"] = (deep_type_to_string(data))
            return Ok({"data": data})
        except Exception as e:
            return Err({'message': str(e)})

class ContractReplicaMesssage(Enum):
    CONTRACT_CREATED = "SUCCESS: Contrato creado exitosamente"
    CONTRACT_UPDATED = "SUCCESS: Contrato actualizado exitosamente"
    ERR_NO_DATA = "Los datos del contrato no fueron encontrados"
    ERR_BUSINESS_AREA = "El campo business_area_id es requerido"
    ERR_CONTRACT_ID = "No se encontro la llave primaria del contrato"

@register_action("negotiation.contracts-clone-integration.created")
def integration_contract_create(data, context):
    try:
        usuario = context['email']
        contract = {}

        contract = data.get('contracts_integration', data.get('contract', None))
        if contract is None:
            raise Exception(f"{ErrorCode.INVALID_DATA}: {ContractReplicaMesssage.ERR_NO_DATA.value}")
        
        if not "business_area_id" in contract:
            raise Exception(
                f"{ErrorCode.INVALID_DATA}: {ContractReplicaMesssage.ERR_BUSINESS_AREA.value}"
            )
        
        contract["contract_id"] = contract.get(
            "contract_integration_id",contract.get(
                "contract_id", None
            )
        )

        if contract["contract_id"] is None:
            raise Exception(
                f"{ErrorCode.INVALID_DATA}: {ContractReplicaMesssage.ERR_CONTRACT_ID.value}"
            )
        
        overbill_authorization = int(
            contract.get('billing_overdraft', 0)
        ) == 1
        contract["overbill_authorization"] = overbill_authorization
        contract["overbill_amount"] = contract.get(
            'billing_overdraft_amount', 0)

        contract["name"] = contract.get("name", "").upper()
        contract["short_name"] = contract.get("short_name", "").upper()
        contract["long_name"] = contract.get("long_name", "").upper()
        
        creation_date = pendulum.now(tz=TZ)
        balance_contract = BalancesContracts(**{
            "balance_contract_id": uuid7(),
            "contract_id": contract["contract_id"],
            "object_status_id": contract["object_status_id"],
            "contract_amount": contract["amount"],
            "invoiced_amount": contract["invoiced_amount"],
            "payment_amount": contract["payed_amount"],
            "settled_amount": contract["settled_amount"],
            "created_by": data.get('created_by', usuario),
            "created_at": data.get('created_at', creation_date),
        })

        data_contract = Contract(**contract)
        with SessionManager() as session_manager:
            data_contract.created_by = contract.get('created_by', usuario)
            data_contract.created_at = contract.get('created_at', creation_date)
            contract_repo = ContractRepository(session_manager)
            contract_repo.create_contract(data_contract)
            contract_repo.add_contract_balance(balance_contract)
            logger.info(f"request_id: {context['request_id']} - sending response: {ContractReplicaMesssage.CONTRACT_CREATED.value}")
            return Ok(ContractReplicaMesssage.CONTRACT_CREATED.value)
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response: {e}")
        return Err(f"Error creating contract: {e}")


@register_action("negotiation.contracts.created")
def negotiation_contract_create(data, context):
    try:
        usuario = context['email']
        contract = {}
        
        contract = data.get('contracts_integration', data.get('contract', None))
        if contract is None:
            raise Exception(
                f"{ErrorCode.INVALID_DATA}: {ContractReplicaMesssage.ERR_NO_DATA.value}"
            )
        
        if not "business_area_id" in contract:
            raise Exception(
                f"{ErrorCode.INVALID_DATA}: {ContractReplicaMesssage.ERR_BUSINESS_AREA.value}"
            )
        
        contract["contract_id"] = contract.get(
            "contract_integration_id",contract.get(
                "contract_id", None
            )
        )
        if contract["contract_id"] is None:
            raise Exception(
                f"{ErrorCode.INVALID_DATA}: {ContractReplicaMesssage.ERR_CONTRACT_ID.value}"
            )
        
        overbill_authorization = int(
            contract.get('billing_overdraft', 0)
        ) == 1
        contract["overbill_authorization"] = overbill_authorization
        contract["overbill_amount"] = contract.get(
            'billing_overdraft_amount', 0)

        contract["name"] = contract.get("name", "").upper()
        contract["short_name"] = contract.get("short_name", "").upper()
        contract["long_name"] = contract.get("long_name", "").upper()

        creation_date = pendulum.now(tz=TZ)
        balance_contract = BalancesContracts(**{
            "balance_contract_id": uuid7(),
            "contract_id": contract["contract_id"],
            "object_status_id": contract["object_status_id"],
            "contract_amount": contract["amount"],
            "invoiced_amount": contract["invoiced_amount"],
            "payment_amount": contract["payed_amount"],
            "settled_amount": contract["settled_amount"],
            "created_by": data.get('created_by', usuario),
            "created_at": data.get('created_at', creation_date),
        })

        data_contract = Contract(**contract)
        with SessionManager() as session_manager:
            data_contract.created_by = contract.get('created_by', usuario)
            data_contract.created_at = contract.get('created_at', creation_date)
            contract_repo = ContractRepository(session_manager)
            contract_repo.create_contract(data_contract)
            contract_repo.add_contract_balance(balance_contract)
            logger.info(f"request_id: {context['request_id']} - sending response: {ContractReplicaMesssage.CONTRACT_CREATED.value}")
            return Ok(ContractReplicaMesssage.CONTRACT_CREATED.value)
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response: {e}")
        return Err(f"Error creating contract: {e}")


@register_action("negotiation.contracts-clone-integration.updated")
def integration_contract_update(data, context):
    try:
        usuario = context['email']
        contract = {}
        contract = data.get('contracts_integration', data.get('contract', None))
        if contract is None:
            raise Exception(
                f"{ErrorCode.INVALID_DATA}: {ContractReplicaMesssage.ERR_NO_DATA.value}"
            )

        if not "business_area_id" in contract:
            raise Exception(
                f"{ErrorCode.INVALID_DATA}: {ContractReplicaMesssage.ERR_BUSINESS_AREA.value}"
            )

        contract["contract_id"] = contract.get(
            "contract_integration_id",contract.get("contract_id", None)
        )
        if contract["contract_id"] is None:
            raise Exception(
                f"{ErrorCode.INVALID_DATA}: {ContractReplicaMesssage.ERR_CONTRACT_ID.value}"
            )
        
        overbill_authorization = int(
            contract.get('billing_overdraft', 0)
        ) == 1
        contract["overbill_authorization"] = overbill_authorization
        contract["overbill_amount"] = contract.get(
            'billing_overdraft_amount', 0)

        contract["name"] = contract.get("name", "").upper()
        contract["short_name"] = contract.get("short_name", "").upper()
        contract["long_name"] = contract.get("long_name", "").upper()
        
        creation_date = pendulum.now(tz=TZ)
        balance_contract = BalancesContracts(**{
            "balance_contract_id": uuid7(),
            "contract_id": contract["contract_id"],
            "object_status_id": contract["object_status_id"],
            "contract_amount": contract["amount"],
            "invoiced_amount": contract["invoiced_amount"],
            "payment_amount": contract["payed_amount"],
            "settled_amount": contract["settled_amount"],
            "updated_by": data.get('updated_by', usuario),
            "updated_at": data.get('updated_at', creation_date),
        })
        data_contract = Contract(**contract)
        with SessionManager() as session_manager:
            data_contract.updated_by = contract.get('updated_by', usuario)
            data_contract.updated_at = contract.get('updated_at', creation_date)
            contract_repo = ContractRepository(session_manager)
            contract_repo.update_contract(data_contract)
            contract_repo.add_contract_balance(balance_contract)
            logger.info(f"request_id: {context['request_id']} - sending response: {ContractReplicaMesssage.CONTRACT_UPDATED.value}")
            return Ok(ContractReplicaMesssage.CONTRACT_UPDATED.value)
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response: {e}")
        return Err(f"Error updating contract: {e}")


@register_action("negotiation.contracts.updated")
def negotiation_contract_update(data, context):
    try:
        usuario = context['email']
        contract = {}
        contract = data.get('contracts_integration', data.get('contract', None))
        if contract is None:
            raise Exception(
                f"{ErrorCode.INVALID_DATA}: {ContractReplicaMesssage.ERR_NO_DATA.value}"
            )
        
        if not "business_area_id" in contract:
            raise Exception(
                f"{ErrorCode.INVALID_DATA}: {ContractReplicaMesssage.ERR_BUSINESS_AREA.value}"
            )
        
        contract["contract_id"] = contract.get(
            "contract_integration_id",contract.get(
                "contract_id", None
            )
        )

        if contract["contract_id"] is None:
            raise Exception(
                f"{ErrorCode.INVALID_DATA}: {ContractReplicaMesssage.ERR_CONTRACT_ID.value}"
            )
        
        overbill_authorization = int(
            contract.get('billing_overdraft', 0)
        ) == 1
        contract["overbill_authorization"] = overbill_authorization
        contract["overbill_amount"] = contract.get(
            'billing_overdraft_amount', 0)

        contract["name"] = contract.get("name", "").upper()
        contract["short_name"] = contract.get("short_name", "").upper()
        contract["long_name"] = contract.get("long_name", "").upper()

        creation_date = pendulum.now(tz=TZ)
        balance_contract = BalancesContracts(**{
            "balance_contract_id": uuid7(),
            "contract_id": contract["contract_id"],
            "object_status_id": contract["object_status_id"],
            "contract_amount": contract["amount"],
            "invoiced_amount": contract["invoiced_amount"],
            "payment_amount": contract["payed_amount"],
            "settled_amount": contract.get("settled_amount", None),
            "updated_by": data.get('updated_by', usuario),
            "updated_at": data.get('updated_at', creation_date),
        })
        data_contract = Contract(**contract)
        with SessionManager() as session_manager:
            data_contract.updated_by = contract.get('updated_by', usuario)
            data_contract.updated_at = contract.get('updated_at', creation_date)
            contract_repo = ContractRepository(session_manager)
            contract_repo.update_contract(data_contract)
            contract_repo.add_contract_balance(balance_contract)
            logger.info(f"request_id: {context['request_id']} - sending response: {ContractReplicaMesssage.CONTRACT_UPDATED.value}")
            return Ok(ContractReplicaMesssage.CONTRACT_UPDATED.value)
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response: {e}")
        return Err(f"Error updating contract: {e}")


def billed_amount_contract(session, contract_id):
    try:

        billed_amount_contract = ContractRepository(session).billed_amount_contract(contract_id)

        return billed_amount_contract
    
    except Exception as e:
        logger.error(f"billed_amount_contract: {e}")
        return Err(e)
    
def paid_amount_contract(session, contract_id):
    try:
        paid_amount_contract = ContractRepository(session).paid_amount_contract(contract_id)

        return paid_amount_contract
    
    except Exception as e:
        logger.error(f"paid_amount_contract")
        return Err(e)

def update_paid_billing_amount_contract(session, filters_contract):
    try:
        ContractRepository(session).update_paid_billing_amount_contract(filters_contract)
    except Exception as e:
        logger.error(f"update_paid_billing_amount_contract: {e}")
        return Err(e)