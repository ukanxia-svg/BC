from result import Ok, Err
import uuid_extensions.uuid7 as uuid7
import logging
from sqlalchemy.exc import IntegrityError
import pendulum
import json
from domain.entities.customers.customer_address_preference import (
    CustomerAddressPreference,
)
from domain.entities.customers.customer_names_preference import CustomerNamesPreferences
from domain.entities.customers.shared_customers import SharedCustomers
from domain.utils.constants import TZ
from domain.utils.constants import ErrorCode
from domain.entities.customers.customers import (
    CustomerAccounts,
    CustomerRegister,
    Customers,
)
from domain.entities.customers.customer_address import CustomerAddress
from domain.entities.customers.customer_names import CustomerNames
from domain.entities.customers.customer_name_regimenfiscal import (
    CustomerNameRegimenFiscal,
)
from domain.entities.filter import FilterBilling, UpdateCustomer
from domain.utils.data_sanitization_utils import deep_type_to_string
from domain.utils.status_enums import Generico
from infrastructure.session_manager import SessionManager
from domain.repositories.customer.customers import (
    CustomerAccountRepository,
    CustomerAddressPreferenceRepository,
    CustomerNamesPreferencesRepository,
    CustomerRepository,
    CustomerNameRepository,
    CustomerNameRegimenRepository,
    CustomerAddressRepository,
    SharedCustomerRepository,
)
from domain.utils.replace_to_str import replace_to_str
from domain.entities.filter import FilterBilling, UpdateCustomer
from application.actions.custom_action import register_action

logger = logging.getLogger(__name__)

def get_customer_names_preference(customer_names):
    customer_name_preference = []
    if type(customer_names) == dict:
        if customer_names.get(
            "preference", False) and customer_names["preference"] == "true":
            customer_name_preference = ([
                customer_names["customer_name_id"], 
                customer_names["customer_id"], 
                customer_names["subsidiary_id"]
            ])
    elif type(customer_names) == list:
        for item in customer_names:
            if item.get(
                "preference", False) and item["preference"] == "true":
                customer_name_preference = ([
                    item["customer_name_id"], 
                    item["customer_id"], 
                    item["subsidiary_id"]
                ])
                break
    elif type(customer_names) == CustomerNames:
        customer_name_preference = [
            customer_names.customer_name_id, 
            customer_names.customer_id, 
            customer_names.subsidiary_id
        ] if customer_names.customer_name_id else []
    return customer_name_preference

def fix_customer_name(customer_names):
    for item in customer_names:
        if "name" in item:
            item["customer_name"] = item.pop("name", "")

@register_action("negotiation.customers.created")
def customer_create_in(information, context):
    try: 
        customer = information["customer"]
        usuario = customer.get("created_by", context["email"])
        creation_date = customer.get("created_at", pendulum.now(tz=TZ))
        customer_accounts = information.get("customer_accounts", [])
        shared_customer = information.get("shared_customer", SharedCustomers())
        customer_names = information.get("customer_names", CustomerNames())
        customer_names_regimen = information.get("customer_names_regimen", [])
        if len(customer_names_regimen) > 0:
            for regimen in customer_names_regimen:
                if "customer_names_regimen_id" in regimen:
                    regimen["customer_name_regimenfiscal_id"] = regimen.pop(
                        "customer_names_regimen_id"
                    )
        
        customer_names_list = information.get("customer_names_list", [])
        shared_customer_list = information.get("shared_customer_list", [])
        customer_name_preference = get_customer_names_preference(customer_names)
        if len(customer_name_preference) == 0:
            customer_name_preference = get_customer_names_preference(
                customer_names_list
            )
        data_customer = {
            "customer": customer,
            "customer_accounts": customer_accounts,
            "shared_customer": shared_customer,
            "customer_names": customer_names,
            "customer_names_regimen": customer_names_regimen,
            "customer_names_list": customer_names_list,
            "shared_customer_list": shared_customer_list,
        }
        customer_names = (
            [customer_names] 
            if customer_names_list == [] 
            else customer_names_list
        )
        fix_customer_name(customer_names)
        json = CustomerRegister(**data_customer)

        customer = json.customer
        customer_accounts = json.customer_accounts
        shared_customer = json.shared_customer 
        customer_names = json.customer_names
        customer_names_regimen = json.customer_names_regimen
        customer_names_list = json.customer_names_list
        shared_customer_list = json.shared_customer_list

        with SessionManager() as session_manager:
            customer_repository = CustomerRepository(session_manager)
            customer.created_by = usuario
            customer.created_at = creation_date
            customer_repository.customer_add(customer)

            if customer_accounts:
                customer_account_repository = CustomerAccountRepository(session_manager)
                for account in customer_accounts:
                    account.created_by = usuario
                    account.created_at = creation_date
                    customer_account_repository.customer_accounts_add(account)
            else: 
                logger.warning(f"request_id: {context['request_id']} - sending response: El cliente no tiene cuentas asociadas")

            shared_customer_repository = SharedCustomerRepository(session_manager)
            shared_customers = (
                [shared_customer]
                if shared_customer_list == [] 
                else shared_customer_list
            )
            for shared_customer  in shared_customers:
                shared_customer.created_by = usuario
                shared_customer.created_at = creation_date
                shared_customer_repository.shared_customer_add(shared_customer)
            
            customer_names = (
                [customer_names] 
                if customer_names_list == [] 
                else customer_names_list
            )
            customer_name_repository = CustomerNameRepository(session_manager)
            customer_names_preference_repo = (
                        CustomerNamesPreferencesRepository(session_manager)
                    )

            is_customer_name_preference_set = len(customer_name_preference) > 0
            for customer_name in customer_names:
                customer_name.created_by = usuario
                customer_name.created_at = creation_date

                customer_name_repository.customer_name_add(customer_name)
                if not is_customer_name_preference_set:
                    customer_name_preference = get_customer_names_preference(customer_name)
                    is_customer_name_preference_set = True
                if len(customer_name_preference) > 0:
                    preference_data = {
                        "customer_names_preference_id": uuid7(),
                        "customer_name_id": customer_name_preference[0],
                        "customer_id": customer_name_preference[1],
                        "subsidiary_id": customer_name_preference[2],
                        "created_by": usuario,
                        "created_at": creation_date,
                    }
                    customer_names_preference = (
                        CustomerNamesPreferences(**preference_data)
                    )
                    customer_names_preference_repo.customer_name_preference_add(
                        customer_names_preference
                    )
                    customer_name_preference = []

            
            customer_name_regimen_repo = CustomerNameRegimenRepository(
                session_manager
            )
            for regimen in customer_names_regimen:
                regimen.created_by = usuario
                regimen.created_at = creation_date
                regimen.object_status_id = Generico.ACTIVO.value
                customer_name_regimen_repo.customer_regimen_add(regimen)
            response = "Customer created"
            logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: {response}")
            return Ok(response)
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response: {e}")
        return Err(ErrorCode.ERROR_INTEGRITY.value)


# cliente actualizado
@register_action("negotiation.customers.updated")
def customer_update(information, context):
    try:
        customer = information["customer"]
        usuario = customer.get("updated_by", context["email"])
        update_date = customer.get("updated_at", pendulum.now(tz=TZ))
        customer_accounts = information.get("customer_accounts", [])
        shared_customer = information.get("shared_customer", SharedCustomers())
        customer_names = information.get("customer_names", CustomerNames())
        customer_names_regimen = information.get(
            "customer_names_regimen", []
        )
        if len(customer_names_regimen) > 0:
            for regimen in customer_names_regimen:
                if "customer_names_regimen_id" in regimen:
                    regimen["customer_name_regimenfiscal_id"] = regimen.pop(
                        "customer_names_regimen_id"
                    )
        customer_names_list = information.get("customer_names_list", [])
        shared_customer_list = information.get("shared_customer_list", [])
        customer_name_preference = get_customer_names_preference(customer_names)
        if len(customer_name_preference) == 0:
            customer_name_preference = get_customer_names_preference(
                customer_names_list
            )
        data_customer = {
            "customer": customer,
            "customer_accounts": customer_accounts,
            "shared_customer": shared_customer,
            "customer_names": customer_names,
            "customer_names_regimen": customer_names_regimen,
            "customer_names_list": customer_names_list,
            "shared_customer_list": shared_customer_list,
        }
        customer_names = (
            [customer_names] 
            if customer_names_list == [] 
            else customer_names_list
        )
        fix_customer_name(customer_names)
        json = CustomerRegister(**data_customer)

        customer = json.customer
        customer_accounts = json.customer_accounts
        shared_customer = json.shared_customer 
        customer_names = json.customer_names
        customer_names_regimen = json.customer_names_regimen
        customer_names_list = json.customer_names_list
        shared_customer_list = json.shared_customer_list

        with SessionManager() as session_manager:
            customer_repository = CustomerRepository(session_manager)
            customer.updated_by = usuario
            customer.updated_at = update_date
            customer_repository.update_customer(customer)

            if customer_accounts:
                customer_account_repository = CustomerAccountRepository(session_manager)
                customer_account_repository.customer_accounts_delete(
                    customer.customer_id
                )
                for account in customer_accounts:
                    account.updated_by = usuario
                    account.updated_at = update_date
                    customer_account_repository.customer_accounts_add(account)
            else: 
                logger.warning(f"request_id: {context['request_id']} - sending response: El cliente no tiene cuentas asociadas")

            shared_customer_repository = SharedCustomerRepository(session_manager)
            shared_customers = (
                [shared_customer] 
                if shared_customer_list == [] 
                else shared_customer_list
            )
            for shared_customer in shared_customers:
                shared_customer.updated_by = usuario
                shared_customer.updated_at = update_date
                shared_customer_repository.shared_customer_update(shared_customer)
            
            customer_name_repository = CustomerNameRepository(session_manager)
            customer_names = (
                [customer_names] 
                if customer_names_list == [] 
                else customer_names_list
            )
            is_customer_name_preference_data_set = len(customer_name_preference) > 0
            for customer_name in customer_names:
                customer_name.updated_by = usuario
                customer_name.updated_at = update_date
                
                customer_name_repository.customer_name_update(customer_name)
                if is_customer_name_preference_data_set:
                    customer_names_preference_repo = (
                        CustomerNamesPreferencesRepository(session_manager)
                    )
                    preference_data = {
                        "customer_names_preference_id": uuid7(),
                        "customer_name_id": customer_name_preference[0],
                        "customer_id": customer_name_preference[1],
                        "subsidiary_id": customer_name_preference[2],
                        "updated_by": usuario,
                        "updated_at": update_date,
                    }
                    customer_names_preference = CustomerNamesPreferences(**preference_data)
                    customer_names_preference_repo.customer_name_preference_add(
                        customer_names_preference
                    )
                    is_customer_name_preference_data_set = False
            
            customer_name_regimen_repo = CustomerNameRegimenRepository(
                session_manager
            )
            for regimen in customer_names_regimen:
                customer_name_regimen_repo.customer_regimen_delete(
                    regimen.customer_name_id
                )
                regimen.created_by = usuario
                regimen.updated_by = usuario
                regimen.updated_at = update_date
                regimen.object_status_id = Generico.ACTIVO.value
                customer_name_regimen_repo.customer_regimen_add(regimen)
        response = "Customer updated"
        logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: {response}")
        return Ok(response)
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response: {e}")
        return Err(ErrorCode.ERROR_INTEGRITY.value)


# shared customer creado
@register_action("negotiation.shared-customer.created")
def shared_customer_create(information, context):
    try:
        with SessionManager() as session_manager:
            repository = SharedCustomerRepository(session_manager)
            shared_customer = SharedCustomers(**information)
            repository.shared_customer_add(shared_customer)

        response = "Shared customer created"
        logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: {response}")
        return Ok("Shared customer created")
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response {e}")
        return Err(ErrorCode.ERROR_INTEGRITY.value)

# razon social creada
@register_action("negotiation.customer-names-with-regimen.created")
def customer_name_with_regimen_create(information, context):
        try:
            customer_name = information["customer_name"]
            usuario = customer_name.get("created_by", context["email"])
            creation_time = customer_name.get("created_at", pendulum.now(tz=TZ))
            customer_name_preference = get_customer_names_preference(customer_name)
            is_customer_name_preference_data_set = len(customer_name_preference) > 0
            customer_name_regimen = information["customer_name_regimen"]

            if "name" in customer_name:
                customer_name["customer_name"] = customer_name.pop("name")

            information["customer_name"] = customer_name

            customer_name = CustomerNames(**information["customer_name"])

            customer_name.created_by = usuario
            customer_name.created_at = creation_time

            with SessionManager() as session_manager:
                customer_names_repo = CustomerNameRepository(session_manager)
                customer_names_repo.customer_name_add(customer_name)

                if is_customer_name_preference_data_set:
                    customer_names_preference_repo = CustomerNamesPreferencesRepository(
                        session_manager
                    )
                    preference_data = {
                        "customer_names_preference_id": uuid7(),
                        "customer_name_id": customer_name_preference[0],
                        "customer_id": customer_name_preference[1],
                        "subsidiary_id": customer_name_preference[2],
                        "created_by": usuario,
                        "created_at": creation_time,
                    }
                    customer_names_preference = CustomerNamesPreferences(
                        **preference_data
                    )
                    customer_names_preference_repo.customer_name_preference_add(
                        customer_names_preference
                    )

                customer_name_regimen = (
                    [customer_name_regimen]
                    if type(customer_name_regimen) == dict else customer_name_regimen
                )

                customer_name_regimen_repo = CustomerNameRegimenRepository(
                    session_manager
                )
                for item in customer_name_regimen:
                    if "customer_names_regimen_id" in item:
                        item["customer_name_regimenfiscal_id"] = item.pop(
                            "customer_names_regimen_id"
                        )
                    item["created_by"] = usuario
                    item["created_at"] = creation_time
                    item["object_status_id"] = Generico.ACTIVO.value
                    item["is_preference"] = item.pop("is_preference", 0) == 1
                    customer_name_regimen = CustomerNameRegimenFiscal(**item)
                    customer_name_regimen_repo.customer_regimen_add(
                        customer_name_regimen
                    )

                response = "Customer name created"
                logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: {response}")
                return Ok(response)
        except Exception as e:
            logger.error(f"request_id: {context['request_id']} - sending response: {e}")
            return Err(ErrorCode.ERROR_INTEGRITY.value)


# customer_name_with_regimen updated
@register_action("negotiation.customer-names-with-regimen.updated")
def customer_name_with_regimen_update(information, context):
    try:
        with SessionManager() as session_manager:
            customer_name = information["customer_name"]
            usuario = customer_name.get("updated_by", context["email"])
            update_time = customer_name.get("updated_at", pendulum.now(tz=TZ))
            customer_name_preference = get_customer_names_preference(customer_name)
            is_customer_name_preference_data_set = len(customer_name_preference) > 0
            customer_name_regimen = information["customer_name_regimen"]

            if "name" in customer_name:
                customer_name["customer_name"] = customer_name.pop("name")

            information["customer_name"] = customer_name
            customer_name = CustomerNames(**information["customer_name"])
            customer_name.updated_by = usuario
            customer_name.updated_at = update_time
            customer_names_repo = CustomerNameRepository(session_manager)
            customer_names_repo.customer_name_update(customer_name)
            customer_name_regimen_repo = CustomerNameRegimenRepository(
                session_manager
            )
            customer_name_regimen_repo.customer_regimen_delete(
                customer_name.customer_name_id
            )
            if is_customer_name_preference_data_set:
                customer_names_preference_repo = CustomerNamesPreferencesRepository(
                    session_manager
                )
                preference_data = {
                    "customer_names_preference_id": uuid7(),
                    "customer_name_id": customer_name_preference[0],
                    "customer_id": customer_name_preference[1],
                    "subsidiary_id": customer_name_preference[2],
                    "updated_by": usuario,
                    "updated_at": update_time,
                }
                customer_names_preference = CustomerNamesPreferences(
                    **preference_data
                )
                customer_names_preference_repo.customer_name_preference_add(
                    customer_names_preference
                )

            customer_name_regimen = (
                [customer_name_regimen] 
                if type(customer_name_regimen) == dict else customer_name_regimen
            )

            for item in customer_name_regimen:
                if "customer_names_regimen_id" in item:
                    item["customer_name_regimenfiscal_id"] = item.pop(
                        "customer_names_regimen_id"
                    )
                item["updated_by"] = usuario
                item["updated_at"] = update_time
                item["object_status_id"] = Generico.ACTIVO.value
                item["is_preference"] = item.pop("is_preference", 0) == 1
                customer_name_regimen = CustomerNameRegimenFiscal(**item)
                customer_name_regimen_repo.customer_regimen_add(customer_name_regimen)
        response = "Customer name updated"
        logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: {response}")
        return Ok(response)
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response: {e}")
        return Err(ErrorCode.ERROR_INTEGRITY.value)

# razon social preferente (nueva y actualizar)
@register_action("negotiation.customer-name-preference.done")
def customer_name_preference_create(information, context):
    try:
        with SessionManager() as session_manager:
            repository = CustomerNamesPreferencesRepository(session_manager)
            customer_name_preference = CustomerNamesPreferences(**information)
            repository.customer_name_preference_add(customer_name_preference)
        response = "Customer name preference created/updated"
        logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: {response}")
        return Ok(response)
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response: {e}")
        return Err(ErrorCode.ERROR_INTEGRITY.value)

# direccion nueva
@register_action("negotiation.customer-address.created")
def customer_address_create(information, context):
    try:
        usuario = information.get("created_by", context["email"])
        creation_time = information.get("created_at", pendulum.now(tz=TZ))
        customer_address = information
        customer_address["indoor_number"] = customer_address.pop("numinside", "")
        customer_address["outdoor_number"] = customer_address.pop("numoutside", "")
        customer_address_preference  = information.get("preference", False)

        customer_address["created_by"] = usuario
        customer_address["created_at"] = creation_time

        data_customer_address = CustomerAddress(**customer_address)
        with SessionManager() as session_manager:
            customer_address_repository = CustomerAddressRepository(session_manager)
            data_customer_address = (
                customer_address_repository.fill_customer_address_name_fields(
                    data_customer_address
                )
            )
            is_first_entry = customer_address_repository.customer_address_add(data_customer_address)

            if customer_address_preference or is_first_entry:
                customer_address_preference_repo = CustomerAddressPreferenceRepository(session_manager)
                preference_data = {
                    "customer_address_preference_id": uuid7(),
                    "customer_address_id": data_customer_address.customer_address_id,
                    "customer_name_id": data_customer_address.customer_name_id,
                    "subsidiary_id": data_customer_address.subsidiary_id,
                    "created_by": usuario,
                    "created_at": creation_time,
                }
                customer_address_preference = CustomerAddressPreference(**preference_data)
                customer_address_preference_repo.customer_adress_preference_add(customer_address_preference)
        response = "customer address created"
        logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: {response}")
        return Ok(response)
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response: {e}")
        return Err(ErrorCode.ERROR_INTEGRITY.value)

# direccion actualizada
@register_action("negotiation.customer-address.updated")
def customer_address_update(information, context):
        try:
            usuario = information.get("updated_by", context["email"])
            update_time = information.get("updated_at", pendulum.now(tz=TZ))
            customer_address = information
            customer_address["indoor_number"] = customer_address.pop("numinside", "")
            customer_address["outdoor_number"] = customer_address.pop("numoutside", "")
            customer_address_preference  = information.get("preference", False)

            customer_address["updated_by"] = usuario
            customer_address["updated_at"] = update_time

            data_customer_address = CustomerAddress(**customer_address)
            with SessionManager() as session_manager:
                customer_address_repository = CustomerAddressRepository(session_manager)
                data_customer_address = (
                    customer_address_repository.fill_customer_address_name_fields(
                        data_customer_address
                    )
                )
                customer_address_repository.customer_address_update(data_customer_address)
                if customer_address_preference:
                    customer_address_preference_repo = CustomerAddressPreferenceRepository(session_manager)
                    preference_data = {
                        "customer_address_preference_id": uuid7(),
                        "customer_address_id": data_customer_address.customer_address_id,
                        "customer_name_id": data_customer_address.customer_name_id,
                        "subsidiary_id": data_customer_address.subsidiary_id,
                        "updated_by": usuario,
                        "updated_at": update_time,
                    }
                    customer_address_preference = CustomerAddressPreference(**preference_data)
                    customer_address_preference_repo.customer_adress_preference_add(customer_address_preference)
            response = "customer address updated"
            logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: {response}")
            return Ok(response)
        except Exception as e:
            logger.error(f"request_id: {context['request_id']} - sending response: {e}")
            return Err(ErrorCode.ERROR_INTEGRITY.value)


# direccion preferente nueva
# direccion preferente actualizada
@register_action("negotiation.customer-address-preference.done")
def customer_address_preference(information, context):
    try:
        with SessionManager() as session_manager:
            repository = CustomerAddressPreferenceRepository(session_manager)
            customer_address_preference = CustomerAddressPreference(**information)
            repository.customer_adress_preference_add(customer_address_preference)
        response = "customer address preference created/updated"
        logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: {response}")
        return Ok(response)
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response: {e}")
        return Err(ErrorCode.ERROR_INTEGRITY.value)


@register_action("billing-collect.customer.list.in")
def get_customer_list(_filtersbilling, context):

    filters = FilterBilling(**_filtersbilling)
    with SessionManager() as session_manager:
        customer_repo = CustomerRepository(session_manager=session_manager)

        customers = customer_repo.apply_customer_filters(filters)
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


@register_action("billing-collect.all-customers.list.in")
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
            search_and_list_customers_results = customer_repo.search_or_list_customers(
                filters
            )
        return Ok(search_and_list_customers_results)
    except IntegrityError as e:
        logger.error(
            f"Error de integridad de datos: {e}", stack_info=True, exc_info=True
        )
        return Err(ErrorCode.ERROR_INTEGRITY.value)


@register_action("billing-collect.customers-names-by-id.list.in")
def get_customers_names_by_id(data, context):
    with SessionManager() as session_manager:
        filters = FilterBilling(**data)
        customer_name_repo = CustomerRepository(session_manager)
        customer_names = customer_name_repo.get_customers_names_by_id(
            filters.customer_id, filters.customer_integration_id
        )
        return Ok(customer_names)


@register_action("billing-collect.addresses-by-customer-name-id.list.in")
def get_addresses_by_customer_name_id(data, context):
    with SessionManager() as session_manager:
        filters = UpdateCustomer(**data)
        customer_name_repo = CustomerRepository(session_manager)
        customer_names = customer_name_repo.get_addresses_by_customer_name_id(
            filters.customer_name_id,
            filters.customer_name_integration_id
        )
        return Ok(customer_names)


@register_action("billing-collect.customer-regimen-fiscal-by-customer-name-id.list.in")
def get_customer_regimen_fiscal_by_customer_name_id(data, context):
    with SessionManager() as session_manager:
        filters = UpdateCustomer(**data)
        customer_name_repo = CustomerRepository(session_manager)
        customer_names = (
            customer_name_repo.get_customer_regimen_fiscal_by_customer_name_id(
                filters.customer_name_id,
                filters.customer_name_integration_id
            )
        )
        return Ok(customer_names)


@register_action("billing-collect.customer-account-short.list.in")
def get_customer_integration_short_list(data, context):
    with SessionManager() as session_manager:
        filters = FilterBilling(**data)
        filters.action_type = "short"
        customers_list = CustomerRepository(session_manager).get_customer_integration_list(
            filters
        )

        customers_list = [replace_to_str(item) for item in customers_list]

        return Ok(customers_list)

@register_action("billing-collect.customer-account.list.in")
def get_customer_integration_list(data, context):
    with SessionManager() as session_manager:
        filters = FilterBilling(**data)
        customers_list = CustomerRepository(session_manager).get_customer_integration_list(
            filters
        )

        customers_list = [replace_to_str(item) for item in customers_list]

        return Ok(customers_list)