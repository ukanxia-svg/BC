from result import Err, Ok
import logging
import pendulum
from uuid_extensions import uuid7
from domain.entities.customers.customer_address_integration import CustomerAddressIntegration
from domain.entities.customers.customer_address_integration_preference import CustomerAddressIntegrationPreference
from domain.entities.customers.customer_name_regimenfiscal import CustomerNameRegimenFiscal
from domain.entities.customers.customer_names import CustomerNames
from domain.entities.customers.customer_names_integration import CustomerNamesIntegration, CustomerNamesRegimenIntergation
from domain.entities.customers.customer_names_integration_preference import CustomerNamesIntegrationPreferences
from domain.entities.customers.customers import Customers
from domain.entities.customers.customers_integration import CustomerAccountsIntegration, CustomerIntegrationRegister, CustomersIntegration, SharedCustomersIntegration
from domain.repositories.customer.customer_integration import CustomerAccountsIntegrationRepository, CustomerAddressIntegrationPreferenceRepository, CustomerAddressIntegrationRepository, CustomerIntegrationRepository, CustomerNameRegimenIntegrationRepository, CustomerNamesIntegrationPreferencesRepository, CustomerNamesIntegrationRepository, SharedCustomerIntegrationRepository
from domain.repositories.customer.customers import CustomerAccountRepository, CustomerNameRegimenRepository, CustomerNameRepository, SharedCustomerRepository
from domain.utils.constants import TZ, ErrorCode
from domain.utils.status_enums import StatusCustomerNames
from infrastructure.session_manager import SessionManager
from domain.repositories.invoice.invoice_request_repository import InvoiceRequestRepository
from application.actions.invoice.invoice_request import invoice_request_update
from application.actions.custom_action import register_action

logger = logging.getLogger(__name__)


def get_customer_names_preference(customer_names_list):
    preference_dict = {}
    for customer_name in customer_names_list:
        if customer_name["subsidiary_id"] in preference_dict.keys():
            if customer_name.get("preference", "false") == 'true':
                preference_dict[customer_name["subsidiary_id"]] = {
                    "customer_name_integration_id": customer_name["customer_name_integration_id"],
                    "customer_integration_id": customer_name["customer_integration_id"],
                    "subsidiary_id": customer_name["subsidiary_id"],
                }
        else:
            preference_dict[customer_name["subsidiary_id"]] = {
                "customer_name_integration_id": customer_name["customer_name_integration_id"],
                "customer_integration_id": customer_name["customer_integration_id"],
                "subsidiary_id": customer_name["subsidiary_id"],
            }
    
    customer_name_preference_list = []
    for value in preference_dict.values():
        customer_name_preference_list.append(value)
    
    return customer_name_preference_list

@register_action("negotiation.customer-clone-integration.created")
def customer_clone_create_in(information, context):
        try:
            customer_accounts = information["customers_integration_clone"].pop("customer_accounts", [])
            shared_customers = information["customers_integration_clone"].pop("shared_customer")
            customer_names = information["customers_integration_clone"].pop("customer_names")
            customer_names_regimen = information["customers_integration_clone"].pop("customer_names_regimen")
            customer_name_preferences = get_customer_names_preference(customer_names)
            customer = information.get("customers_integration_clone")
            usuario = customer.get("created_by", context["email"])
            creation_time = customer.get("created_at", pendulum.now(TZ))
            customer = CustomersIntegration(**customer)
            customer_accounts = [CustomerAccountsIntegration(**account) for account in customer_accounts]
            shared_customers = [SharedCustomersIntegration(**shared_customer) for shared_customer in shared_customers]
            customer_names = [CustomerNamesIntegration(**customer_name) for customer_name in customer_names]
            for regimen in customer_names_regimen:
                regimen["is_preference"] = True
            
            customer_names_regimen = [CustomerNamesRegimenIntergation(**regimen) for regimen in customer_names_regimen]

            data = {
                "customer_integration_clone": customer,
                "customer_accounts": customer_accounts,
                "shared_customers": shared_customers,
                "customer_names": customer_names
            }

            data_customer = CustomerIntegrationRegister(**data)
            with SessionManager() as session_manager:
                data["customer_integration_clone"].created_by = usuario
                data["customer_integration_clone"].created_at = creation_time
                customer_repo = CustomerIntegrationRepository(session_manager)
                customer_repo.customer_integration_add(data_customer.customer_integration_clone)

                customer_account_repo = CustomerAccountsIntegrationRepository(session_manager)
                if customer_accounts:
                    for account in data_customer.customer_accounts:
                        account.created_by = usuario
                        account.created_at = creation_time
                        customer_account_repo.customer_account_integration_add(account)
                else: 
                    logger.warning(f"request_id: {context['request_id']} - sending response: El cliente no tiene cuentas asociadas")
                
                shared_customer_repo = SharedCustomerIntegrationRepository(session_manager)
                for shared_customer in data_customer.shared_customers:
                    shared_customer.created_by = usuario
                    shared_customer.created_at = creation_time
                    shared_customer_repo.shared_customer_integration_add(shared_customer)

                customer_name_repo = CustomerNamesIntegrationRepository(session_manager)
                parent_customer_name_repo = CustomerNameRepository(session_manager)
                for customer_name in data_customer.customer_names:
                    customer_name.created_by = usuario
                    customer_name.created_at = creation_time
                    parent_customer_name = CustomerNames(
                        customer_name_id=customer_name.customer_name_integration_id,
                        customer_name=customer_name.name,
                        rfc=customer_name.rfc,
                        customer_id=data_customer.customer_integration_clone.customer_id,
                        subsidiary_id=customer_name.subsidiary_id,
                        object_status_id= StatusCustomerNames.INACTIVO.value,
                        created_at=customer_name.created_at,
                        created_by=customer_name.created_by,
                    )
                    customer_name_repo.customer_name_add(customer_name)
                    parent_customer_name_repo.customer_name_add(parent_customer_name)
                
                regimenfiscal_repo = CustomerNameRegimenIntegrationRepository(session_manager)
                parent_regimenfiscal_repo = CustomerNameRegimenRepository(session_manager)
                for regimen in customer_names_regimen:
                    regimen.created_by = usuario
                    regimen.created_at = creation_time
                    parent_regimen = CustomerNameRegimenFiscal(
                        customer_name_regimen_id=regimen.customer_name_regimen_integration_id,
                        customer_name_id=regimen.customer_name_integration_id,
                        cat_regimenfiscal_sat_id=regimen.cat_regimenfiscal_sat_id,
                        created_by=regimen.created_by,
                        created_at=regimen.created_at
                    )
                    regimenfiscal_repo.customer_name_regimen_integration_add(regimen)
                    parent_regimenfiscal_repo.customer_regimen_add(parent_regimen)
                
                customer_name_preference_repo = CustomerNamesIntegrationPreferencesRepository(session_manager)
                for preference in customer_name_preferences:
                    preference["customer_names_integration_preference_id"] = uuid7()
                    preference["created_by"] = usuario
                    preference["created_at"] = creation_time
                    customer_name_preference_repo.customer_name_integration_preference_add(
                        CustomerNamesIntegrationPreferences(**preference)
                    )
        except Exception as e:
            logger.error(f"request_id: {context['request_id']} - sending response {e}")
            return Err(f"{ErrorCode.ERROR_INTEGRITY.value} - {e}")

        response = "SUCCESS: Customer integration created"
        logger.info(f"request_id: {context['request_id']} - sending response: {response}")
        return Ok(response)

@register_action("negotiation.customer-clone-integration.updated")
def customer_update(information, context):
    try:
        customer_accounts = information["customers_integration_clone"].pop("customer_accounts",[])
        shared_customers = information["customers_integration_clone"].pop("shared_customer")
        customer = information.get("customers_integration_clone")
        usuario = customer.get("updated_by", context["email"])
        update_time = customer.get("created_at", pendulum.now(TZ))
        customer = CustomersIntegration(**customer)
        customer_accounts = [CustomerAccountsIntegration(**account) for account in customer_accounts]
        shared_customers = [SharedCustomersIntegration(**shared_customer) for shared_customer in shared_customers]

        data = {
            "customer_integration_clone": customer,
            "customer_accounts": customer_accounts,
            "shared_customers": shared_customers,
            "customer_names": []
        }

        data_customer = CustomerIntegrationRegister(**data)
        with SessionManager() as session_manager:
            data["customer_integration_clone"].updated_by = usuario
            data["customer_integration_clone"].updated_at = update_time
            customer_repo = CustomerIntegrationRepository(session_manager)
            customer_repo.customer_integration_update(data_customer.customer_integration_clone)

            shared_customer_repo = SharedCustomerIntegrationRepository(session_manager)
            for shared_customer in data_customer.shared_customers:
                shared_customer.updated_by = usuario
                shared_customer.updated_at = update_time
                shared_customer_repo.shared_customer_integration_update(shared_customer)

            if customer_accounts:
                customer_account_repo = CustomerAccountsIntegrationRepository(session_manager)
                customer_account_repo.customer_accounts_delete(data_customer.customer_integration_clone.customer_integration_id)
                for account in data_customer.customer_accounts:
                    account.updated_by = usuario
                    account.updated_at = update_time
                    customer_account_repo.customer_account_integration_add(account)
            else: 
                logger.warning(f"request_id: {context['request_id']} - sending response: El cliente no tiene cuentas asociadas")
            

    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response {e}")
        return Err(f"{ErrorCode.ERROR_INTEGRITY.value} - {e}")
    response = "Customer integration updated"
    logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: {response}")
    return Ok(response)

@register_action("negotiation.customer-name-clone-integration.created")
def customer_name_clone_create(information, context):
    try:
        regimenes_fiscales = information["customer_names_integration"].pop("regimen_fiscal")
        for regimen in regimenes_fiscales:
            regimen["is_preference"] = True
        
        preference = information["customer_names_integration"].pop("preference", False)
        customer_name_regimen = information["customer_names_integration"]
        data_customer_name = CustomerNamesIntegration(**customer_name_regimen)
        data_regimen_fiscal = [
            CustomerNamesRegimenIntergation(**regimen) for regimen in regimenes_fiscales
        ]

        usuario = information["customer_names_integration"].get("created_by", context["email"])
        creation_time = information["customer_names_integration"].get("created_at", pendulum.now(TZ))


        with SessionManager() as session_manager:
            data_customer_name.created_by = usuario
            data_customer_name.created_at = creation_time
            customer_name_repo = CustomerNamesIntegrationRepository(session_manager)
            parent_customer_name_repo = CustomerNameRepository(session_manager)
            customer_name_repo.customer_name_add(data_customer_name)

            parent_customer_name = CustomerNames(
                customer_name_id=data_customer_name.customer_name_integration_id,
                customer_name=data_customer_name.name,
                rfc=data_customer_name.rfc,
                customer_id=customer_name_repo.get_parent_customer_id(
                    data_customer_name.customer_integration_id
                ),
                subsidiary_id=data_customer_name.subsidiary_id,
                object_status_id=StatusCustomerNames.INACTIVO.value,
                created_at=creation_time,
                created_by=usuario,
            )
            parent_customer_name_repo.customer_name_add(parent_customer_name)

            if preference == 'true':
                preference_data =  {
                    "customer_names_integration_preference_id": uuid7(),
                    "customer_name_integration_id": customer_name_regimen[
                        "customer_name_integration_id"
                    ],
                    "customer_integration_id": customer_name_regimen[
                        "customer_integration_id"
                    ],
                    "subsidiary_id": customer_name_regimen["subsidiary_id"],
                    "created_by": usuario,
                    "created_at": creation_time
                }
                customer_name_preference_repo = CustomerNamesIntegrationPreferencesRepository(session_manager)
                data_preference = CustomerNamesIntegrationPreferences(**preference_data)
                customer_name_preference_repo.customer_name_integration_preference_add(
                    data_preference
                )
            
            regimen_fiscal_repo = CustomerNameRegimenIntegrationRepository(session_manager)
            parent_regimenfiscal_repo = CustomerNameRegimenRepository(session_manager)
            for regimen in data_regimen_fiscal:
                regimen.created_by = usuario
                regimen.created_at = creation_time
                regimen_fiscal_repo.customer_name_regimen_integration_add(regimen)
                parent_regimen = CustomerNameRegimenFiscal(
                    customer_name_regimen_id=regimen.customer_name_regimen_integration_id,
                    customer_name_id=regimen.customer_name_integration_id,
                    cat_regimenfiscal_sat_id=regimen.cat_regimenfiscal_sat_id,
                    created_by=regimen.created_by,
                    created_at=regimen.created_at
                )
                parent_regimenfiscal_repo.customer_regimen_add(parent_regimen)
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response {e}")
        return Err(f"{ErrorCode.ERROR_INTEGRITY.value} - {e}")

    response = "Customer name integration created"
    logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: {response}")
    return Ok(response)

@register_action("negotiation.customer-name-clone-integration.updated")
def customer_name_clone_update(information, context):
    try:
        regimenes_fiscales = information["customer_names_integration"].pop("regimen_fiscal")
        for regimen in regimenes_fiscales:
            regimen["is_preference"] = True
        preference = information["customer_names_integration"].pop("preference", False)
        customer_name_regimen = information["customer_names_integration"]
        data_customer_name = CustomerNamesIntegration(**customer_name_regimen)
        data_regimen_fiscal = [CustomerNamesRegimenIntergation(**regimen) for regimen in regimenes_fiscales]
        usuario = information["customer_names_integration"].get("updated_by", context["email"])
        update_time = information["customer_names_integration"].get("updated_at", pendulum.now(TZ))

        with SessionManager() as session_manager:
            data_customer_name.updated_by = usuario
            data_customer_name.updated_at = update_time
            customer_name_repo = CustomerNamesIntegrationRepository(session_manager)
            customer_name_repo.customer_name_update(data_customer_name)
            parent_customer_name = CustomerNames(
                customer_name_id=data_customer_name.customer_name_integration_id,
                customer_name=data_customer_name.name,
                rfc=data_customer_name.rfc,
                customer_id=customer_name_repo.get_parent_customer_id(
                    data_customer_name.customer_integration_id
                ),
                subsidiary_id=data_customer_name.subsidiary_id,
                object_status_id=StatusCustomerNames.INACTIVO.value,
                updated_at=update_time,
                updated_by=usuario,
            )
            parent_customer_name_repo = CustomerNameRepository(session_manager)
            parent_customer_name_repo.customer_name_update(parent_customer_name)

            if preference == 'true':
                preference_data =  {
                    "customer_names_integration_preference_id": uuid7(),
                    "customer_name_integration_id": customer_name_regimen[
                        "customer_name_integration_id"
                    ],
                    "customer_integration_id": customer_name_regimen[
                        "customer_integration_id"
                    ],
                    "subsidiary_id": customer_name_regimen["subsidiary_id"],
                    "updated_by": usuario,
                    "updated_at": update_time
                }
                customer_name_preference_repo = CustomerNamesIntegrationPreferencesRepository(session_manager)
                customer_name_preference_repo.customer_name_integration_preference_add(
                    CustomerNamesIntegrationPreferences(**preference_data)
                )

            regimen_fiscal_repo = CustomerNameRegimenIntegrationRepository(session_manager)
            regimen_fiscal_repo.customer_name_regimen_delete(data_customer_name.customer_name_integration_id)
            parent_regimenfiscal_repo = CustomerNameRegimenRepository(session_manager)
            parent_regimenfiscal_repo.customer_regimen_delete(data_customer_name.customer_name_integration_id)
            for regimen in data_regimen_fiscal:
                regimen.updated_by = usuario
                regimen.updated_at = update_time
                regimen_fiscal_repo.customer_name_regimen_integration_add(regimen)
                parent_regimen = CustomerNameRegimenFiscal(
                    customer_name_regimen_id=regimen.customer_name_regimen_integration_id,
                    customer_name_id=regimen.customer_name_integration_id,
                    cat_regimenfiscal_sat_id=regimen.cat_regimenfiscal_sat_id,
                    updated_by=regimen.updated_by,
                    updated_at=regimen.updated_at
                )
                parent_regimenfiscal_repo.customer_regimen_add(parent_regimen)
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response {e}")
        return Err(f"{ErrorCode.ERROR_INTEGRITY.value} - {e}")
    response = "Customer name integration updated"
    logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: {response}")
    return Ok(response)

@register_action("negotiation.customer-address-clone-integration.created")
def customer_address_create(information, context):
    try:
        customer_address = information["customers_address_integration"]
        customer_address["indoor_number"] = customer_address.pop("numinside", "")
        customer_address["outdoor_number"] = customer_address.pop("numoutside", "")
        preference = customer_address.pop("preference", False)
        usuario = customer_address.get("created_by", context["email"])
        creation_time = customer_address.get("created_at", pendulum.now(TZ))
        with SessionManager() as session_manager:
            data_customer_address = CustomerAddressIntegration(**customer_address)
            data_customer_address.created_by = usuario
            data_customer_address.created_at = creation_time
            customer_address_repo = CustomerAddressIntegrationRepository(session_manager)
            data_customer_address = (
                customer_address_repo.fill_customer_address_name_fields(
                    data_customer_address
                )
            )
            customer_address_repo.customer_address_integration_add(data_customer_address)
            customer_address_repo.create_parent_customer_address(data_customer_address)
            if preference == 'true':
                preference_data = {
                    "customer_address_integration_preference_id": uuid7(),
                    "customer_address_integration_id": customer_address["customer_address_integration_id"],
                    "customer_name_integration_id": customer_address["customer_name_integration_id"],
                    "subsidiary_id": customer_address["subsidiary_id"],
                    "created_by": usuario,
                    "created_at": creation_time
                }
                customer_address_preference_repo = CustomerAddressIntegrationPreferenceRepository(session_manager)
                customer_address_preference_repo.customer_adress_preference_add(
                    CustomerAddressIntegrationPreference(**preference_data)
                )
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response {e}")
        return Err(f"{ErrorCode.ERROR_INTEGRITY.value} - {e}")
    response = "Customer address integration created"
    logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: {response}")
    return Ok(response)

@register_action("negotiation.customer-address-clone-integration.updated")
def customer_address_update(information, context):
    try:
        customer_address = information["customers_address_integration"]
        preference = customer_address.pop("preference", False)
        usuario = customer_address.get("updated_by", context["email"])
        update_time = customer_address.get("updated_at", pendulum.now(TZ))
        customer_address["indoor_number"] = customer_address.pop("numinside", "")
        customer_address["outdoor_number"] = customer_address.pop("numoutside", "")
        data_customer_address = CustomerAddressIntegration(**customer_address)
        with SessionManager() as session_manager:
            customer_address_repo = CustomerAddressIntegrationRepository(session_manager)
            data_customer_address.updated_by = usuario
            data_customer_address.updated_at = update_time
            data_customer_address = (
                customer_address_repo.fill_customer_address_name_fields(
                    data_customer_address
                )
            )
            customer_address_repo.customer_address_integration_update(data_customer_address)
            customer_address_repo.update_parent_customer_address(data_customer_address)
            if preference == 'true':
                preference_data = {
                    "customer_address_integration_preference_id": uuid7(),
                    "customer_address_integration_id": customer_address["customer_address_integration_id"],
                    "customer_name_integration_id": customer_address["customer_name_integration_id"],
                    "subsidiary_id": customer_address["subsidiary_id"],
                    "updated_by": usuario,
                    "updated_at": update_time
                }
                customer_address_preference_repo = CustomerAddressIntegrationPreferenceRepository(session_manager)
                customer_address_preference_repo.customer_adress_preference_add(
                    CustomerAddressIntegrationPreference(**preference_data)
                )
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response {e}")
        return Err(f"{ErrorCode.ERROR_INTEGRITY.value} - {e}")
    response = "Customer address integration updated"
    logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: {response}")
    return Ok(response)

def convert_fields_to_dict(fields):
    result = {}
    for field in fields:
        key = field.get("key")
        value = field.get("value", {})
        result[key] = value.get("string_value")
    return result

@register_action("negotiation.integration-request.response.out")
def update_shared_customer(data, context):
    logger.info(f"[FLUJO-CUSTOMER] Received data: {data}")
    if isinstance(data, dict) and "data" in data and "fields" in data["data"]:
        dataEvent = convert_fields_to_dict(data["data"]["fields"])
    else:
        dataEvent = data.get("data", {})  

    if not dataEvent:
        logger.info("No se pudo extraer dataEvent del mensaje")
        return Err("Invalid data format")

    if "reference_key" not in dataEvent or not dataEvent["reference_key"] or "customer_id" not in dataEvent or not dataEvent["customer_id"]:
        return Err("Not enough data to update the shared customer")

    new_data = {
        "reference_key": dataEvent["reference_key"],
        "updated_at": pendulum.now(TZ)
    }
    if context.get("email"):
        new_data["updated_by"] = context["email"]
        
    with SessionManager() as session_manager:
        repository = SharedCustomerRepository(session_manager)
        invoice_repo = InvoiceRequestRepository(session=session_manager.session)
        customer_id = dataEvent.get("customer_id", "")
        
        data_to_update = repository.get_by_id(customer_id, "customer_id")
        list(repository.UPDATE_DATA(new_data, data_to_update))

        customer_name_id = dataEvent.get("customer_name_id", "")
        short_name = dataEvent.get("short_name", "")
        if customer_name_id and short_name:
            data_customers = session_manager.session.get(Customers, customer_id)
            if data_customers:
                data_customers.short_name = short_name
                data_customers.updated_by = context["email"]
                data_customers.updated_at = pendulum.now(TZ)
                session_manager.session.add(data_customers)
            else:
                logger.info(f"No se encontró el cliente con ID: {customer_id}")

            data_customer_names = session_manager.session.get(CustomerNames, customer_name_id)
            if data_customer_names:
                data_customer_names.short_name = short_name
                data_customer_names.updated_by = context["email"]
                data_customer_names.updated_at = pendulum.now(TZ)
                session_manager.session.add(data_customer_names)
            else:
                logger.info(f"No se encontró el customer_name con ID: {customer_name_id}")
        else:
            logger.info("No se actualizó el short_name correctamente por falta de datos")
        
        account_sap = dataEvent.get("account_sap", "")
        if account_sap:
            customer_account_repository = CustomerAccountRepository(session_manager)
            customer_account_repository.customer_accounts_update(customer_id, account_sap)
        else:
            logger.info(f"No se proporcionó account_sap para el id: {customer_id}")

        try:
            verify = invoice_repo.verify_customer_id(customer_id)
            logger.info(f"[FLUJO-CUSTOMER] Verificación de customer_id resultado")
            if verify:
                response = invoice_request_update(verify.customer_id)
                logger.info(f"[FLUJO-CUSTOMER] invoice_request_update completado, tipo respuesta: {type(response)}")
                return response
            logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: {response}")
        except Exception as e:
            logger.error(f"[FLUJO-CUSTOMER] Error en negotiation.customers.created: {e}")
            return Ok("It was updated correctly")
    return Ok("It was updated correctly") 
