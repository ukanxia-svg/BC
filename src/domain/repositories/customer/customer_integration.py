from typing import List
from sqlalchemy import and_, update
from sqlalchemy.orm.exc import NoResultFound
from sqlmodel import select
from domain.entities.catalogs.cat_cities import CatCities
from domain.entities.catalogs.cat_countries import CatCountries
from domain.entities.catalogs.cat_municipalities import CatMunicipalities
from domain.entities.catalogs.cat_neighborhoods import CatNeighborhoods
from domain.entities.catalogs.cat_states import CatStates
from domain.entities.catalogs.cat_zips import CatZips
from domain.entities.customers.customer_address import CustomerAddress
from domain.entities.customers.customer_address_integration_preference import CustomerAddressIntegrationPreference
from domain.entities.customers.customer_name_regimenfiscal import CustomerNameRegimenFiscal
from domain.entities.customers.customer_names import CustomerNames
from domain.entities.customers.customer_names_integration_preference import CustomerNamesIntegrationPreferences
from domain.entities.customers.customer_address_integration import CustomerAddressIntegration
from domain.entities.customers.customer_names_integration import CustomerNamesIntegration, CustomerNamesRegimenIntergation
from domain.entities.customers.customers_integration import CustomerAccountsIntegration, CustomersIntegration, SharedCustomersIntegration
from domain.utils.status_enums import CustomerAddressStatus, StatusCustomerNames
from uuid_extensions import uuid7


class CustomerIntegrationRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def customer_integration_add(self, customer: CustomersIntegration):
        self.session_manager.session.add(customer)
        self.session_manager.session.flush()

    def customer_integration_update(self, customer: CustomersIntegration):
        query = update(CustomersIntegration).where(CustomersIntegration.customer_integration_id == customer.customer_integration_id).values(
            name=customer.name,
            short_name=customer.short_name,
            long_name=customer.long_name,
            rfc=customer.rfc,
            zip_code=customer.zip_code,
            object_id=customer.object_id,
            status_id=customer.status_id,
            object_status_id=customer.object_status_id,
            cat_region_id=customer.cat_region_id,
            cat_country_id=customer.cat_country_id,
            cat_state_id=customer.cat_state_id,
            subsidiary_id=customer.subsidiary_id,
            customer_email_1=customer.customer_email_1,
            customer_email_2=customer.customer_email_2,
            customer_phone_1=customer.customer_phone_1,
            customer_phone_2=customer.customer_phone_2,
            reference_key=customer.reference_key,
            customer_parent_id=customer.customer_parent_id,
            customer_special=customer.customer_special,
            customer_diamond=customer.customer_diamond,
            cat_customer_classification_id=customer.cat_customer_classification_id,
            account_sap_cie=customer.account_sap_cie,
            fundation_date=customer.fundation_date,
            customer_slogan=customer.customer_slogan,
            customer_logo=customer.customer_logo,
            customer_history=customer.customer_history,
            cofepris_permission_number=customer.cofepris_permission_number,
            customer_number=customer.customer_number,
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush() 

    def get_customer_integration_by_id(self, customer_integration_d):
        query = select(CustomersIntegration).where(CustomersIntegration.customer_integration_id == customer_integration_d)

        results =  self.session_manager.session.exec(query).first()

        return results

class CustomerAccountsIntegrationRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
    
    def customer_account_integration_add(self, customer_account: CustomerAccountsIntegration):
        self.session_manager.session.add(customer_account)
        self.session_manager.session.flush()

    def customer_account_integration_update(self, customer_account: CustomerAccountsIntegration):
        query = update(CustomerAccountsIntegration).where(CustomerAccountsIntegration.customer_account_integration_id == customer_account.customer_account_integration_id).values(
            account_group_sap_id=customer_account.account_group_sap_id,
            customer_integration_id=customer_account.customer_integration_id,
            account_sap=customer_account.account_sap,
            associated_account=customer_account.associated_account,
            object_status_id=customer_account.object_status_id,
            updated_by=customer_account.updated_by,
            updated_at=customer_account.updated_at
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()

class SharedCustomerIntegrationRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def shared_customer_integration_add(self, shared_customer: SharedCustomersIntegration):
        self.session_manager.session.add(shared_customer)
        self.session_manager.session.flush()

    def shared_customer_integration_update(self, shared_customer: SharedCustomersIntegration):
        query = update(SharedCustomersIntegration).where(SharedCustomersIntegration.customer_integration_id == shared_customer.customer_integration_id).values(
            shared_customer_integration_id=shared_customer.shared_customer_integration_id,
            customer_integration_id=shared_customer.customer_integration_id,
            subsidiary_id=shared_customer.subsidiary_id,
            object_status_id=shared_customer.object_status_id,
            reference_key=shared_customer.reference_key,
            updated_by=shared_customer.updated_by,
            updated_at=shared_customer.updated_at
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()

class CustomerNamesIntegrationRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def customer_name_add(self, customer_name: CustomerNamesIntegration):
        self.session_manager.session.add(customer_name)
        self.session_manager.session.flush()

    def customer_name_update(self, customer_name: CustomerNamesIntegration):
        query = update(CustomerNamesIntegration).where(CustomerNamesIntegration.customer_name_integration_id == customer_name.customer_name_integration_id).values(
            name=customer_name.name,
            short_name=customer_name.short_name,
            long_name=customer_name.long_name,
            customer_integration_id=customer_name.customer_integration_id,
            rfc=customer_name.rfc,
            object_status_id=customer_name.object_status_id,
            subsidiary_id=customer_name.subsidiary_id,
            updated_by=customer_name.updated_by,
            updated_at=customer_name.updated_at
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()

    def create_parent_customer_name(self, customer_name: CustomerNamesIntegration):
        parent_id_query = select(CustomersIntegration.customer_id).where(
            CustomersIntegration.customer_integration_id == customer_name.customer_integration_id
            )
        parent_id = self.session_manager.session.exec(parent_id_query).one()
        parent_customer_name = CustomerNames(
            customer_name_id=customer_name.customer_name_integration_id,
            customer_name=customer_name.name,
            rfc=customer_name.rfc,
            customer_id=parent_id,
            subsidiary_id=customer_name.subsidiary_id,
            object_status_id= StatusCustomerNames.INACTIVO.value,
            created_at=customer_name.created_at,
            created_by=customer_name.created_by
        )
        self.session_manager.session.add(parent_customer_name)
        self.session_manager.session.flush()
    
    def update_parent_customer_name(self, customer_name: CustomerNamesIntegration):
        query = update(CustomerNames).where(
            CustomerNames.customer_name_id == customer_name.customer_name_integration_id).values(
            customer_name=customer_name.name,
            rfc=customer_name.rfc,
            subsidiary_id=customer_name.subsidiary_id,
            updated_by=customer_name.updated_by,
            updated_at=customer_name.updated_at
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()
        

class CustomerNameRegimenIntegrationRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def customer_name_regimen_integration_add(self, customer_name_regimen: CustomerNamesRegimenIntergation):
        self.session_manager.session.add(customer_name_regimen)
        self.session_manager.session.flush()

    def customer_name_regimen_integration_update(self, customer_name_regimen: CustomerNamesRegimenIntergation):
        query = update(CustomerNamesRegimenIntergation).where(CustomerNamesRegimenIntergation.customer_name_regimen_integration_id == customer_name_regimen.customer_name_regimen_integration_id).values(
            customer_name_integration_id=customer_name_regimen.customer_name_integration_id,
            cat_regimenfiscal_sat_id=customer_name_regimen.cat_regimenfiscal_sat_id,
            updated_by=customer_name_regimen.updated_by,
            updated_at=customer_name_regimen.updated_at
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()
    
    def add_regimen_to_parent_customer_name(self, customer_name_regimen: CustomerNamesRegimenIntergation):
        parent_regimen = CustomerNameRegimenFiscal(
           customer_name_regimenfiscal_id=uuid7(),
           customer_name_id = customer_name_regimen.customer_name_integration_id,
           cat_regimenfiscal_sat_id = customer_name_regimen.cat_regimenfiscal_sat_id,
           created_by = customer_name_regimen.created_by,
           created_at = customer_name_regimen.created_at,
           is_preference=True
        )
        self.session_manager.session.add(parent_regimen)
        self.session_manager.session.flush()
    
    def update_regimen_in_parent_customer_name(self, customer_name_regimen: CustomerNamesRegimenIntergation):
        query = update(CustomerNameRegimenFiscal).where(
            CustomerNameRegimenFiscal.customer_name_id == customer_name_regimen.customer_name_integration_id).values(
            cat_regimenfiscal_sat_id=customer_name_regimen.cat_regimenfiscal_sat_id,
            updated_by=customer_name_regimen.updated_by,
            updated_at=customer_name_regimen.updated_at
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()

class CustomerAddressIntegrationRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
       
    def customer_address_integration_add(self, customer_address: CustomerAddressIntegration):
        self.session_manager.session.add(customer_address)
        self.session_manager.session.flush()


    def fill_customer_address_name_fields(self, customer_address: CustomerAddressIntegration):
        try:
            query = select(CatCountries).where(CatCountries.cat_country_id == customer_address.cat_country_id)
            country = self.session_manager.session.exec(query).one()
            customer_address.country = country.name
        except NoResultFound:
            customer_address.country = None

        try:
            query = select(CatStates).where(CatStates.cat_state_id == customer_address.cat_state_id)
            state = self.session_manager.session.exec(query).one()
            customer_address.state = state.name
        except NoResultFound:
            customer_address.state = None

        try:
            query = select(CatCities).where(CatCities.cat_city_id == customer_address.cat_city_id)
            city = self.session_manager.session.exec(query).one()
            customer_address.borough = city.name
        except NoResultFound:
            customer_address.borough = None

        try:
            query = select(CatMunicipalities).where(CatMunicipalities.cat_municipality_id == customer_address.cat_municipality_id)
            municipality = self.session_manager.session.exec(query).one()
            customer_address.locality = municipality.name
        except NoResultFound:
            customer_address.locality = None

        try:
            query = select(CatZips).where(CatZips.cat_zip_id == customer_address.cat_zip_id)
            zip_code = self.session_manager.session.exec(query).one()
            customer_address.zip_code = zip_code.zip_code
        except NoResultFound:
            customer_address.zip_code = None

        try:
            query = select(CatNeighborhoods).where(CatNeighborhoods.cat_neighborhood_id == customer_address.cat_neighborhood_id)
            neighborhood = self.session_manager.session.exec(query).one()
            customer_address.neighborhood = neighborhood.name
        except NoResultFound:
            customer_address.neighborhood = None

        return customer_address
    
    def customer_address_integration_update(self, customer_address: CustomerAddressIntegration):
        exists_customer_address = self.session_manager.session.get(CustomerAddressIntegration, customer_address.customer_address_integration_id)
        if not exists_customer_address:
            raise Exception("Customer Address not found")
        query = update(CustomerAddressIntegration).where(
            CustomerAddressIntegration.customer_address_integration_id == customer_address.customer_address_integration_id
            ).values(
            name=customer_address.name,
            short_name=customer_address.short_name,
            long_name=customer_address.long_name,
            cat_customer_address_type_id=customer_address.cat_customer_address_type_id,
            object_status_id=customer_address.object_status_id,
            customer_name_integration_id=customer_address.customer_name_integration_id,
            cat_region_id=customer_address.cat_region_id,
            cat_country_id=customer_address.cat_country_id,
            cat_state_id=customer_address.cat_state_id,
            cat_city_id=customer_address.cat_city_id,
            cat_municipality_id=customer_address.cat_municipality_id,
            cat_zip_id=customer_address.cat_zip_id,
            cat_neighborhood_id=customer_address.cat_neighborhood_id,
            subsidiary_id=customer_address.subsidiary_id,
            numinside=customer_address.numinside,
            numoutside=customer_address.numoutside,
            street=customer_address.street,
            phone_1=customer_address.phone_1,
            phone_2=customer_address.phone_2,
            email_1=customer_address.email_1,
            email_2=customer_address.email_2,
            updated_by=customer_address.updated_by,
            updated_at=customer_address.updated_at,
            outdoor_number=customer_address.outdoor_number,
            indoor_number=customer_address.indoor_number,
            country=customer_address.country,
            state=customer_address.state,
            borough=customer_address.borough,
            locality=customer_address.locality,
            zip_code=customer_address.zip_code,
            neighborhood=customer_address.neighborhood
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()
    
    def create_parent_customer_address(self, customer_address: CustomerAddressIntegration):
        parent_address = CustomerAddress(
            customer_address_id=customer_address.customer_address_integration_id,
            customer_name_id=customer_address.customer_name_integration_id,
            street=customer_address.street,
            outdoor_number=customer_address.outdoor_number,
            indoor_number=customer_address.indoor_number,
            neighborhood=customer_address.neighborhood,
            zip_code=customer_address.zip_code,
            locality=customer_address.locality,
            borough=customer_address.borough,
            cat_region_id=customer_address.cat_region_id,
            cat_country_id=customer_address.cat_country_id,
            cat_state_id=customer_address.cat_state_id,
            cat_city_id=customer_address.cat_city_id,
            cat_municipality_id=customer_address.cat_municipality_id,
            cat_zip_id=customer_address.cat_zip_id,
            cat_neighborhood_id=customer_address.cat_neighborhood_id,
            cat_customer_address_type_id=customer_address.cat_customer_address_type_id,
            state=customer_address.state,
            country=customer_address.country,
            object_status_id=CustomerAddressStatus.INACTIVO.value,
            created_at=customer_address.created_at,
            created_by=customer_address.created_by,
            subsidiary_id=customer_address.subsidiary_id
        )
        self.session_manager.session.add(parent_address)
        self.session_manager.session.flush()

    def update_parent_customer_address(self, customer_address: CustomerAddressIntegration):
        query = update(CustomerAddress).where(
            CustomerAddress.customer_address_id == customer_address.customer_address_integration_id).values(
                customer_name_id=customer_address.customer_name_integration_id,
                street=customer_address.street,
                outdoor_number=customer_address.outdoor_number,
                indoor_number=customer_address.indoor_number,
                neighborhood=customer_address.neighborhood,
                zip_code=customer_address.zip_code,
                locality=customer_address.locality,
                borough=customer_address.borough,
                cat_region_id=customer_address.cat_region_id,
                cat_country_id=customer_address.cat_country_id,
                cat_state_id=customer_address.cat_state_id,
                cat_city_id=customer_address.cat_city_id,
                cat_municipality_id=customer_address.cat_municipality_id,
                cat_zip_id=customer_address.cat_zip_id,
                cat_neighborhood_id=customer_address.cat_neighborhood_id,
                cat_customer_address_type_id=customer_address.cat_customer_address_type_id,
                state=customer_address.state,
                country=customer_address.country,
                object_status_id=CustomerAddressStatus.INACTIVO.value,
                updated_by=customer_address.updated_by,
                updated_at=customer_address.updated_at,
                subsidiary_id=customer_address.subsidiary_id
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()


class CustomerNamesIntegrationPreferencesRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def customer_name_integration_preference_add(self, customer_name_preferences: CustomerNamesIntegrationPreferences):
        query = select(CustomerNamesIntegrationPreferences).where(
            and_(
                CustomerNamesIntegrationPreferences.customer_integration_id == customer_name_preferences.customer_integration_id,
                CustomerNamesIntegrationPreferences.subsidiary_id == customer_name_preferences.subsidiary_id
            )
        )
        exist_customer_name_preference = self.session_manager.session.exec(query).one_or_none()
        if exist_customer_name_preference:
            query = update(CustomerNamesIntegrationPreferences).where(
                and_(
                    CustomerNamesIntegrationPreferences.customer_integration_id == customer_name_preferences.customer_integration_id,
                    CustomerNamesIntegrationPreferences.subsidiary_id == customer_name_preferences.subsidiary_id
                )
            ).values(
                customer_integration_id = customer_name_preferences.customer_integration_id,
                customer_name_integration_id = customer_name_preferences.customer_name_integration_id,
                subsidiary_id = customer_name_preferences.subsidiary_id,
                updated_by = customer_name_preferences.updated_by,
                updated_at = customer_name_preferences.updated_at
            )
            self.session_manager.session.execute(query)
        else:
            self.session_manager.session.add(customer_name_preferences)

class CustomerAddressIntegrationPreferenceRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def customer_adress_preference_add(self, customer_address_preference: CustomerAddressIntegrationPreference):
        query = select(CustomerAddressIntegrationPreference).where(
            and_(
                CustomerAddressIntegrationPreference.customer_name_integration_id== customer_address_preference.customer_name_integration_id,
                CustomerAddressIntegrationPreference.subsidiary_id == customer_address_preference.subsidiary_id,
            )
        )
        exist_customer_address_preference = self.session_manager.session.exec(query).one_or_none()
        if exist_customer_address_preference:
            query = update(CustomerAddressIntegrationPreference).where(
                and_(
                    CustomerAddressIntegrationPreference.customer_name_integration_id == customer_address_preference.customer_name_integration_id,
                    CustomerAddressIntegrationPreference.subsidiary_id == customer_address_preference.subsidiary_id
                )
            ).values(
                customer_address_integration_preference_id = customer_address_preference.customer_address_integration_preference_id,
                customer_name_integration_id = customer_address_preference.customer_name_integration_id,
                customer_address_integration_id = customer_address_preference.customer_address_integration_id,
                subsidiary_id = customer_address_preference.subsidiary_id,
                updated_by = customer_address_preference.updated_by,
                updated_at = customer_address_preference.updated_at
            )
            self.session_manager.session.execute(query)
        else:
            self.session_manager.session.add(customer_address_preference)