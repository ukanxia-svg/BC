from result import Ok, Err
import logging
from sqlalchemy.exc import IntegrityError
import pendulum
import json
from domain.utils.constants import TZ
from domain.utils.constants import ErrorCode
from domain.entities.customers.customers import CustomerAccounts, CustomerRegister, Customers
from domain.entities.customers.customer_address import CustomerAddress
from domain.entities.customers.customer_names import CustomerNames
from domain.entities.customers.customer_name_regimenfiscal import (
    CustomerNameRegimenFiscal,
)
from domain.entities.filter import FilterBilling, UpdateCustomer
from domain.utils.data_sanitization_utils import deep_type_to_string
from infrastructure.session_manager import SessionManager
from domain.repositories.customer.customers import (
    CustomerAccountRepository,
    CustomerRepository,
    CustomerNameRepository,
    CustomerNameRegimenRepository,
    CustomerAddressRepository,
)
from domain.utils.replace_to_str import replace_to_str
from domain.entities.filter import FilterBilling, UpdateCustomer
from application.actions.custom_action import register_action

logger = logging.getLogger(__name__)

@register_action("negotiation.customers.created") 
def customer_create_in(information, context):
    with SessionManager() as session_manager:
        usuario = context["email"]
        customer = information['customer']

        if 'zip' in customer:
            customer['zip_code'] = customer.pop('zip')

        information['customer'] = customer

        json = CustomerRegister(**information)
     
        for item in json.customer_accounts:
            lista_customer_accounts = item

        customer = deep_type_to_string(json.customer)
     
        data_customer = Customers(**customer)
        data_customer_account = lista_customer_accounts

        # data_customer_name = CustomerNames(**data_customer.get("name"))
        
        #TODO:PENDIENTE REALIZAR LA SINCRONIZACIÓN DE RAZONES SOCIALES Y DIRECCIONES
        # data_customer_regimenfiscal = CustomerNameRegimenFiscal(**information.get("customer_names").get("customer_name_regimenfiscal"))
        # data_customer_addresss = CustomerAddress(**information.get("customer_names").get("customers_address"))
        customer_repository = CustomerRepository(session_manager)
        data_customer.updated_by = usuario
        data_customer.created_by = usuario
        data_customer.created_at = pendulum.now(tz=TZ)
        data_customer.updated_at = pendulum.now(tz=TZ)
        customer_repository.customer_add(data_customer)
        session_manager.session.flush() 
        customer_account_repository = CustomerAccountRepository(session_manager)
        data_customer_account.created_by = usuario
        data_customer_account.updated_by = usuario
        data_customer_account.created_at = pendulum.now(tz=TZ)
        data_customer_account.updated_at = pendulum.now(tz=TZ) 
        customer_account_repository.customer_accounts_add(data_customer_account)
        
        #customer_name_repository = CustomerNameRepository(session_manager)
        # data_customer_name.updated_by = usuario
        # data_customer_name.created_by = usuario
        # data_customer_name.created_at = pendulum.now(tz=TZ)
        # data_customer_name.updated_at = pendulum.now(tz=TZ)
        # customer_name_repository.customer_name_add(data_customer_name)
        # customer_name_regimen_repository = CustomerNameRegimenRepository(session_manager)
        # data_customer_regimenfiscal.updated_by = usuario
        # data_customer_regimenfiscal.created_by = usuario
        # data_customer_regimenfiscal.created_at = pendulum.now(tz=TZ)
        # data_customer_regimenfiscal.updated_at = pendulum.now(tz=TZ)
        # customer_name_regimen_repository.customer_regimen_add(data_customer_regimenfiscal)
        #customer_address_repository = CustomerAddressRepository(session_manager)
        # data_customer_addresss.updated_by = usuario
        # data_customer_addresss.created_by = usuario
        # data_customer_addresss.created_at = pendulum.now(tz=TZ)
        # data_customer_addresss.updated_at = pendulum.now(tz=TZ)
        # customer_address_repository.customer_address_add(data_customer_addresss)

        return Ok("Customer created")

@register_action("negotiation.customer-names-with-regimen.created") 
def CustomerNameWithRegimen(informacion, context):
    with SessionManager() as session_manager:
        usuario = context["email"]
        
        customer_name = informacion['customer_name']
        customer_name_regimen = informacion['customer_name_regimen']


        if 'name' in customer_name:
            customer_name['customer_name'] = customer_name.pop('name')

        informacion['customer_name'] = customer_name

        for item in customer_name_regimen:
            lista_customer_regimen = item

        CustomerAndRegimen = CustomerNames(**informacion['customer_name'])
        customer_name_regimen = lista_customer_regimen

        if 'customer_names_regimen_id' in customer_name_regimen:
            customer_name_regimen['customer_name_regimenfiscal_id'] = customer_name_regimen.pop('customer_names_regimen_id')

        customer_name_regimen_fiscal = customer_name_regimen

        customer_name_regimen = CustomerNameRegimenFiscal(**customer_name_regimen_fiscal)

        CustomerAndRegimen.created_by = usuario
        CustomerAndRegimen.created_at = pendulum.now(tz=TZ)
        CustomerAndRegimen.updated_by = usuario
        CustomerAndRegimen.updated_at = pendulum.now(tz=TZ)

        customer_name_regimen.created_by = usuario
        customer_name_regimen.created_at = pendulum.now(tz=TZ)
        customer_name_regimen.updated_by = usuario
        customer_name_regimen.updated_at = pendulum.now(tz=TZ)
        data_customerNames = CustomerNameRepository(session_manager)
        data_customer_name_regimen = CustomerNameRegimenRepository(session_manager)

        # 'ERROR:  insert or update on table "customer_names" violates foreign key constraint "customer_names_customer_id_fkey"\nDETAIL:  Key (customer_id)=(4b6f1659-fb39-4015-b0aa-4b780ad7d750) is not present in table "customers".\n'
        data_customerNames.customer_name_add(CustomerAndRegimen)
        session_manager.session.flush()
        data_customer_name_regimen.customer_regimen_add(customer_name_regimen)
    
        

        return Ok("Customer created")




@register_action("billing-collect.customer.list.in")
def get_customer_list(_filtersbilling, context):

    filters = FilterBilling(**_filtersbilling)
    with SessionManager() as session_manager:
        customer_repo = CustomerRepository(session_manager=session_manager)
        search_term = (
            filters.search_customer if hasattr(filters, "search_customer") else None
        )
        customers = customer_repo.apply_customer_filters(search_customer=search_term)
        formatted_results = [replace_to_str(customer.dict()) for customer in customers]

        return Ok(formatted_results)


@register_action("billing-collect.customer.search.in")
def search_customer_action(_filtersbilling, context):
    filters = FilterBilling(**_filtersbilling)

    with SessionManager() as session_manager:
        customer_repo = CustomerRepository(session_manager)
        search_results = customer_repo.search_customers(name=filters.search_customer)

        formatted_results = [replace_to_str(customer) for customer in search_results]

        return Ok(formatted_results)


@register_action("billing-collect.customer.list-all.in")
def get_list_all_customers(data, context):
    with SessionManager() as session_manager:
        customer_repo = CustomerRepository(session_manager)
        search_results = customer_repo.list_all_customers()

        formatted_results = [replace_to_str(customer) for customer in search_results]

        return Ok(formatted_results)
    
@register_action("billing-collect.customer.search-and-list-all.in")
def get_search_or_list_customers(data, context):
    filters = FilterBilling(**data)
    try:
        with SessionManager() as session_manager:
            customer_repo = CustomerRepository(session_manager)
            search_and_list_customers_results = customer_repo.search_or_list_customers(filters)
        return Ok(search_and_list_customers_results)
    except IntegrityError as e:
        logger.error( f"Error de integridad de datos: {e}", stack_info=True, exc_info=True)
        return Err(ErrorCode.ERROR_INTEGRITY.value)
    

