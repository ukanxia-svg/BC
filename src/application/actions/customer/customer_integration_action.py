from result import Err, Ok
import logging
import pendulum
from uuid_extensions import uuid7
from domain.entities.customers.customer_address_integration import CustomerAddressIntegration
from domain.entities.customers.customer_address_integration_preference import CustomerAddressIntegrationPreference
from domain.entities.customers.customer_names_integration import CustomerNamesIntegration, CustomerNamesRegimenIntergation
from domain.entities.customers.customer_names_integration_preference import CustomerNamesIntegrationPreferences
from domain.entities.customers.customers_integration import CustomerAccountsIntegration, CustomerIntegrationRegister, CustomersIntegration, SharedCustomersIntegration
from domain.repositories.customer.customer_integration import CustomerAccountsIntegrationRepository, CustomerAddressIntegrationPreferenceRepository, CustomerAddressIntegrationRepository, CustomerIntegrationRepository, CustomerNameRegimenIntegrationRepository, CustomerNamesIntegrationPreferencesRepository, CustomerNamesIntegrationRepository, SharedCustomerIntegrationRepository
from domain.utils.constants import TZ, ErrorCode
from infrastructure.session_manager import SessionManager
from application.actions.custom_action import register_action

logger = logging.getLogger(__name__)

# cliente creado
@register_action("negotiation.customer-clone-integration.created")
def customer_clone_create_in(information, context):
        try:
            customer_accounts = information["customers_integration_clone"].pop("customer_accounts")
            shared_customers = information["customers_integration_clone"].pop("shared_customer")
            customer_names = information["customers_integration_clone"].pop("customer_names")
            customer_name_preference = []
            for customer_name in customer_names:
                if "preference" in customer_name:
                    preference = customer_name.pop("preference", "")
                    if preference == "true":
                        customer_name_preference = [
                            customer_name["customer_name_integration_id"],
                            customer_name["customer_integration_id"],
                            customer_name["subsidiary_id"]
                        ]
                        break
            customer = information.get("customers_integration_clone")
            customer = CustomersIntegration(**customer)
            customer_accounts = [CustomerAccountsIntegration(**account) for account in customer_accounts]
            shared_customers = [SharedCustomersIntegration(**shared_customer) for shared_customer in shared_customers]
            customer_names = [CustomerNamesIntegration(**customer_name) for customer_name in customer_names]

            data = {
                "customer_integration_clone": customer,
                "customer_accounts": customer_accounts,
                "shared_customers": shared_customers,
                "customer_names": customer_names
            }

            data_customer = CustomerIntegrationRegister(**data)
            with SessionManager() as session_manager:
                data["customer_integration_clone"].created_by = context["email"]
                data["customer_integration_clone"].created_at = pendulum.now(TZ)
                customer_repo = CustomerIntegrationRepository(session_manager)
                customer_repo.customer_integration_add(data_customer.customer_integration_clone)

                customer_account_repo = CustomerAccountsIntegrationRepository(session_manager)
                for account in data_customer.customer_accounts:
                    account.created_by = context["email"]
                    account.created_at = pendulum.now(TZ)
                    customer_account_repo.customer_account_integration_add(account)
                
                shared_customer_repo = SharedCustomerIntegrationRepository(session_manager)
                for shared_customer in data_customer.shared_customers:
                    shared_customer.created_by = context["email"]
                    shared_customer.created_at = pendulum.now(TZ)
                    shared_customer_repo.shared_customer_integration_add(shared_customer)

                customer_name_repo = CustomerNamesIntegrationRepository(session_manager)
                for customer_name in data_customer.customer_names:
                    customer_name.created_by = context["email"]
                    customer_name.created_at = pendulum.now(TZ)
                    customer_name_repo.customer_name_add(customer_name)
                
                if len(customer_name_preference) > 0:
                    custommer_names_preference_repo = CustomerNamesIntegrationPreferencesRepository(session_manager)
                    preference_data = {
                        "customer_names_integration_preference_id": uuid7(),
                        "customer_name_integration_id": customer_name_preference[0],
                        "customer_integration_id": customer_name_preference[1],
                        "subsidiary_id": customer_name_preference[2]
                    }
                    custommer_names_preference_repo.customer_name_integration_preference_add(
                        CustomerNamesIntegrationPreferences(**preference_data)
                    )
        except Exception as e:
            logger.error(e)
            return Err(ErrorCode.INVALID_DATA.value)

        return Ok("Customer integration created")

# cliente actualizado
@register_action("negotiation.customer-clone-integration.updated")
def customer_update(information, context):
    try:
        customer_accounts = information["customers_integration_clone"].pop("customer_accounts")
        shared_customers = information["customers_integration_clone"].pop("shared_customer")
        customer_names = information["customers_integration_clone"].pop("customer_names")
        customer_name_preference = []
        for customer_name in customer_names:
            if "preference" in customer_name:
                preference = customer_name.pop("preference", "")
                if preference == "true":
                    customer_name_preference = [
                        customer_name["customer_name_integration_id"],
                        customer_name["customer_integration_id"],
                        customer_name["subsidiary_id"]
                    ]
                    break
        customer = information.get("customers_integration_clone")
        customer = CustomersIntegration(**customer)
        customer_accounts = [CustomerAccountsIntegration(**account) for account in customer_accounts]
        shared_customers = [SharedCustomersIntegration(**shared_customer) for shared_customer in shared_customers]
        customer_names = [CustomerNamesIntegration(**customer_name) for customer_name in customer_names]

        data = {
            "customer_integration_clone": customer,
            "customer_accounts": customer_accounts,
            "shared_customers": shared_customers,
            "customer_names": customer_names
        }

        data_customer = CustomerIntegrationRegister(**data)
        with SessionManager() as session_manager:
            data["customer_integration_clone"].updated_by = context["email"]
            data["customer_integration_clone"].updated_at = pendulum.now(TZ)
            customer_repo = CustomerIntegrationRepository(session_manager)
            customer_repo.customer_integration_update(data_customer.customer_integration_clone)

            customer_account_repo = CustomerAccountsIntegrationRepository(session_manager)
            for account in data_customer.customer_accounts:
                account.updated_by = context["email"]
                account.updated_at = pendulum.now(TZ)
                customer_account_repo.customer_account_integration_update(account)
            
            shared_customer_repo = SharedCustomerIntegrationRepository(session_manager)
            for shared_customer in data_customer.shared_customers:
                shared_customer.updated_by = context["email"]
                shared_customer.updated_at = pendulum.now(TZ)
                shared_customer_repo.shared_customer_integration_update(shared_customer)

            customer_name_repo = CustomerNamesIntegrationRepository(session_manager)
            for customer_name in data_customer.customer_names:
                customer_name.updated_by = context["email"]
                customer_name.updated_at = pendulum.now(TZ)
                customer_name_repo.customer_name_update(customer_name)

            if len(customer_name_preference) > 0:
                custommer_names_preference_repo = CustomerNamesIntegrationPreferencesRepository(session_manager)
                preference_data = {
                    "customer_names_integration_preference_id": uuid7(),
                    "customer_name_integration_id": customer_name_preference[0],
                    "customer_integration_id": customer_name_preference[1],
                    "subsidiary_id": customer_name_preference[2]
                }
                custommer_names_preference_repo.customer_name_integration_preference_add(
                    CustomerNamesIntegrationPreferences(**preference_data)
                )
    except Exception as e:
        logger.error(e)
        return Err(ErrorCode.INVALID_DATA.value)
    return Ok("Customer integration updated")

# razon social creada
@register_action("negotiation.customer-name-clone-integration.created")
def customer_name_clone_create(information, context):
    try:
        regimenes_fiscales = information["customer_names_integration"].pop("regimen_fiscal")
        preference = information["customer_names_integration"].pop("preference", False)
        customer_name_regimen = information["customer_names_integration"]
        data_customer_name = CustomerNamesIntegration(**customer_name_regimen)
        data_regimen_fiscal = [
            CustomerNamesRegimenIntergation(**regimen) for regimen in regimenes_fiscales
        ]

        with SessionManager() as session_manager:
            data_customer_name.created_by = context["email"]
            data_customer_name.created_at = pendulum.now(TZ)
            customer_name_repo = CustomerNamesIntegrationRepository(session_manager)
            customer_name_repo.customer_name_add(data_customer_name)

            if preference == 'true':
                preference_data =  {
                    "customer_names_integration_preference_id": uuid7(),
                    "customer_name_integration_id": customer_name_regimen[
                        "customer_name_integration_id"
                    ],
                    "customer_integration_id": customer_name_regimen[
                        "customer_integration_id"
                    ],
                    "subsidiary_id": customer_name_regimen["subsidiary_id"]
                }
                customer_name_preference_repo = CustomerNamesIntegrationPreferencesRepository(session_manager)
                data_preference = CustomerNamesIntegrationPreferences(**preference_data)
                customer_name_preference_repo.customer_name_integration_preference_add(
                    data_preference
                )
            
            regimen_fiscal_repo = CustomerNameRegimenIntegrationRepository(session_manager)
            for regimen in data_regimen_fiscal:
                regimen.created_by = context["email"]
                regimen.created_at = pendulum.now(TZ)
                regimen_fiscal_repo.customer_name_regimen_integration_add(regimen)
    except Exception as e:
        logger.error(e)
        return Err(ErrorCode.INVALID_DATA.value)

    return Ok("Customer name integration created")

# razon social actualizada 
@register_action("negotiation.customer-name-clone-integration.updated")
def customer_name_clone_update(information, context):
    try:
        regimenes_fiscales = information["customer_names_integration"].pop("regimen_fiscal")
        preference = information["customer_names_integration"].pop("preference", False)
        customer_name_regimen = information["customer_names_integration"]
        data_customer_name = CustomerNamesIntegration(**customer_name_regimen)
        data_regimen_fiscal = [CustomerNamesRegimenIntergation(**regimen) for regimen in regimenes_fiscales]

        with SessionManager() as session_manager:
            data_customer_name.updated_by = context["email"]
            data_customer_name.updated_at = pendulum.now(TZ)
            customer_name_repo = CustomerNamesIntegrationRepository(session_manager)
            customer_name_repo.customer_name_update(data_customer_name)

            if preference == 'true':
                preference_data =  {
                    "customer_names_integration_preference_id": uuid7(),
                    "customer_name_integration_id": customer_name_regimen[
                        "customer_name_integration_id"
                    ],
                    "customer_integration_id": customer_name_regimen[
                        "customer_integration_id"
                    ],
                    "subsidiary_id": customer_name_regimen["subsidiary_id"]
                }
                customer_name_preference_repo = CustomerNamesIntegrationPreferencesRepository(session_manager)
                customer_name_preference_repo.customer_name_integration_preference_add(
                    CustomerNamesIntegrationPreferences(**preference_data)
                )

            regimen_fiscal_repo = CustomerNameRegimenIntegrationRepository(session_manager)
            for regimen in data_regimen_fiscal:
                regimen.updated_by = context["email"]
                regimen.updated_at = pendulum.now(TZ)
                regimen_fiscal_repo.customer_name_regimen_integration_update(regimen)
    except Exception as e:
        logger.error(e)
        return Err(ErrorCode.INVALID_DATA.value)
    return Ok("Customer name integration updated")

# direccion nueva
@register_action("negotiation.customer-address-clone-integration.created")
def customer_address_create(information, context):
    try:
        customer_address = information["customers_address_integration"]
        preference = customer_address.pop("preference", False)
        data_customer_address = CustomerAddressIntegration(**customer_address)
        with SessionManager() as session_manager:
            data_customer_address.created_by = context["email"]
            data_customer_address.created_at = pendulum.now(TZ)
            customer_address_repo = CustomerAddressIntegrationRepository(session_manager)
            customer_address_repo.customer_address_integration_add(data_customer_address)
            if preference == 'true':
                preference_data = {
                    "customer_address_integration_preference_id": uuid7(),
                    "customer_address_integration_id": customer_address["customer_address_integration_id"],
                    "customer_name_integration_id": customer_address["customer_name_integration_id"],
                    "subsidiary_id": customer_address["subsidiary_id"]
                }
                customer_address_preference_repo = CustomerAddressIntegrationPreferenceRepository(session_manager)
                customer_address_preference_repo.customer_adress_preference_add(
                    CustomerAddressIntegrationPreference(**preference_data)
                )
    except Exception as e:
        logger.error(e)
        return Err(ErrorCode.INVALID_DATA.value)
    return Ok("Customer address integration created")

# direccion actualizada
@register_action("negotiation.customer-address-clone-integration.updated")
def customer_address_update(information, context):
    try:
        customer_address = information["customers_address_integration"]
        preference = customer_address.pop("preference", False)
        data_customer_address = CustomerAddressIntegration(**customer_address)
        with SessionManager() as session_manager:
            data_customer_address.updated_by = context["email"]
            data_customer_address.updated_at = pendulum.now(TZ)
            customer_address_repo = CustomerAddressIntegrationRepository(session_manager)
            customer_address_repo.customer_address_integration_update(data_customer_address)
            if preference == 'true':
                preference_data = {
                    "customer_address_integration_preference_id": uuid7(),
                    "customer_address_integration_id": customer_address["customer_address_integration_id"],
                    "customer_name_integration_id": customer_address["customer_integration_id"],
                    "subsidiary_id": customer_address["subsidiary_id"]
                }
                customer_address_preference_repo = CustomerAddressIntegrationPreferenceRepository(session_manager)
                customer_address_preference_repo.customer_adress_preference_add(
                    CustomerAddressIntegrationPreference(**preference_data)
                )
    except Exception as e:
        logger.error(e)
        return Err(ErrorCode.INVALID_DATA.value)
    return Ok("Customer address integration updated")
