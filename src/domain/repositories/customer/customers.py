import uuid
from venv import logger
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy import delete, update, and_, or_, literal, alias, BigInteger
from domain.entities.customers.customer_address_integration import CustomerAddressIntegration
from domain.entities.customers.customer_address_integration_preference import CustomerAddressIntegrationPreference
from domain.entities.customers.customer_names_integration import CustomerNamesIntegration, CustomerNamesRegimenIntergation
from domain.entities.customers.customer_names_integration_preference import CustomerNamesIntegrationPreferences
from domain.entities.customers.customers import CustomerAccounts, Customers, SubsidiaryCustomerClassBlockDays, SubsidiaryCustomerCreditDays
from domain.entities.customers.customer_address import CustomerAddress
from domain.entities.customers.customer_names import CustomerNames
from domain.entities.customers.customer_name_regimenfiscal import (
    CustomerNameRegimenFiscal,
)
from domain.entities.customers.customers_integration import CustomerAccountsIntegration, CustomersIntegration, SharedCustomersIntegration
from domain.entities.customers.shared_customers import SharedCustomers
from domain.entities.catalogs.cat_countries import CatCountries
from domain.entities.catalogs.cat_states import CatStates
from domain.entities.catalogs.cat_cities import CatCities
from domain.entities.catalogs.cat_municipalities import CatMunicipalities
from domain.entities.catalogs.cat_zips import CatZips
from domain.entities.catalogs.cat_neighborhoods import CatNeighborhoods
from domain.entities.filter import FilterBilling, UpdateCustomer
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.customers.customer_address_preference import CustomerAddressPreference
from domain.entities.customers.customer_names_preference import CustomerNamesPreferences
from sqlmodel import func, or_, select, and_, text, column, cast, String, case
from typing import List, Optional
from sqlalchemy.orm import selectinload
from sqlalchemy.orm.exc import NoResultFound
from domain.entities.invoice.invoice_fix_data import InvoiceFixData
from domain.entities.invoice.invoices import Invoices
from domain.repositories.base_repository import BaseRepository
from domain.utils.constants import TZ, Subsidiaries, MAX_ROWS, SCHEMA_BILLING
from domain.utils.status_enums import CustomerAddressStatus, StatusClient, Generico, StatusCustomerNames
import pendulum

import logging
logger = logging.getLogger(__name__)

class CustomerRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def customer_add(self, customer: Customers):
        customer.customer_diamond = customer.customer_diamond == 1
        self.session_manager.session.add(customer)
        self.session_manager.session.flush() 

    def link_customer(self, _filterupdate: UpdateCustomer):
        query = select(Customers).where(
            Customers.customer_id == _filterupdate["customer_id"]
        )
        customer = self.session_manager.session.exec(query).one()

        customer.customer_name_id = None
        customer.short_name = None
        customer.name = None
        customer.long_name = None
        customer.rfc = None
        customer.zip_code = None
        customer.sap_reference = None
        customer.cie_sap = None
        customer.subsidiary_id = None

        if _filterupdate.associate:
            customer.customer_name_id = _filterupdate.customer_id
            customer.short_name = _filterupdate.short_name
            customer.name = _filterupdate.name
            customer.long_name = _filterupdate.long_name
            customer.rfc = _filterupdate.rfc
            customer.zip_code = _filterupdate.zip_code
            customer.sap_reference = _filterupdate.sap_reference
            customer.cie_sap = _filterupdate.cie_sap
            customer.subsidiary_id = _filterupdate.subsidiary_id

        self.session_manager.session.add(customer)
        self.session_manager.session.commit()

    def list_all_customers(self) -> List[dict]:
        query = select(Customers)
        customers = self.session_manager.session.exec(query).all()

        result_list = []
        for customer in customers:
            customer_dict = {
                "customer_id": str(customer.customer_id),
                "name": customer.name,
                "created_at": customer.created_at.isoformat() if customer.created_at else None,
                "updated_at": customer.updated_at.isoformat() if customer.updated_at else None,
                "customer_names": []
            }

            query_names = select(CustomerNames).where(CustomerNames.customer_id == customer.customer_id)
            customer_names = self.session_manager.session.exec(query_names).all()
            for name in customer_names:
                name_dict = {
                    "customer_name_id": str(name.customer_name_id),
                    "customer_name": name.customer_name,
                    "rfc": name.rfc,
                    "customers_address": [],
                    "cat_regimenfiscal_sat": []
                }

                query_regimen = (
                    select(CustomerNameRegimenFiscal, CatRegimenfiscalSat)
                    .join(CatRegimenfiscalSat, CustomerNameRegimenFiscal.cat_regimenfiscal_sat_id == CatRegimenfiscalSat.cat_regimenfiscal_sat_id)
                    .where(CustomerNameRegimenFiscal.customer_name_id == name.customer_name_id)
                )
                regimen_results = self.session_manager.session.exec(query_regimen).all()
                for regimen, cat in regimen_results:
                    cat_dict = {
                        "cat_regimenfiscal_sat_id": str(cat.cat_regimenfiscal_sat_id),
                        "regimenfiscal_sat": cat.regimenfiscal_sat,
                        "short_name": cat.short_name,
                        "name": cat.name,
                        "long_name": cat.long_name
                    }
                    name_dict["cat_regimenfiscal_sat"].append(cat_dict)

                query_address = select(CustomerAddress).where(CustomerAddress.customer_name_id == name.customer_name_id)
                customer_addresses = self.session_manager.session.exec(query_address).all()
                for address in customer_addresses:
                    address_dict = {
                        "customer_address_id": str(address.customer_address_id),
                        "street": address.street,
                        "zip_code": address.zip_code,
                        "locality": address.locality,
                        "borough": address.borough
                    }
                    name_dict["customers_address"].append(address_dict)

                customer_dict["customer_names"].append(name_dict)

            result_list.append(customer_dict)

        return result_list

    def apply_customer_filters(self, filters: FilterBilling = None):
        query = select(
            Customers
        ).join(
            SharedCustomers, SharedCustomers.customer_id == Customers.customer_id, isouter=True
        ).where(
            SharedCustomers.subsidiary_id == filters.subsidiary_id
        )

        if(filters.search_customer):
            search_pattern = f"%{filters.search_customer.upper()}%"
            query = query.where(
                or_(
                    func.upper(Customers.name).like(search_pattern),
                    func.upper(Customers.rfc).like(search_pattern),
                    func.upper(Customers.short_name).like(search_pattern),
                    func.upper(Customers.long_name).like(search_pattern),
                    func.upper(Customers.zip_code).like(search_pattern),
                    func.upper(Customers.sap_reference).like(search_pattern),
                    func.upper(Customers.cie_sap).like(search_pattern),
                    func.upper(Customers.subsidiary_id).like(search_pattern)
                )
            ).limit(30)

        customers = self.session_manager.session.exec(query).all()
        return customers

    def search_customers(self, name: Optional[str] = None) -> List[dict]:
        query = (select(
                Customers, 
                CustomerNames, 
                CustomerAddress, 
                CatRegimenfiscalSat
            ).join(CustomerNames, Customers.customer_id == CustomerNames.customer_id)
            .join(CustomerAddress, CustomerNames.customer_name_id == CustomerAddress.customer_name_id)
            .join(CustomerNameRegimenFiscal, CustomerNames.customer_name_id == CustomerNameRegimenFiscal.customer_name_id)
            .join(CatRegimenfiscalSat, CustomerNameRegimenFiscal.cat_regimenfiscal_sat_id == CatRegimenfiscalSat.cat_regimenfiscal_sat_id)
        ).order_by(Customers.name).limit(5)
        if not name:
            results= self.session_manager.session.exec(query).all()
            formatted_results = []
            for customer, customer_name, customer_address, cat_regimenfiscal_sat in results:
                full_address = ", ".join(filter(None, [
                    customer_address.street,
                    customer_address.outdoor_number,
                    customer_address.indoor_number,
                    customer_address.neighborhood,
                    customer_address.zip_code,
                    customer_address.country,
                    customer_address.locality,
                    customer_address.borough,
                    customer_address.state
                ]))
                formatted_results.append({
                    "customer_id": customer.customer_id,
                    "name": customer.name,
                    "customer_name_id": customer_name.customer_name_id,
                    "customer_name": customer_name.customer_name,
                    "rfc": customer_name.rfc,
                    "customer_address_id": customer_address.customer_address_id,
                    "full_address": full_address,
                    "street": customer_address.street,
                    "zip_code": customer_address.zip_code,
                    "locality": customer_address.locality,
                    "borough": customer_address.borough,
                    "outdoor_number": customer_address.outdoor_number,
                    "indoor_number": customer_address.indoor_number,
                    "neighborhood": customer_address.neighborhood,
                    "country": customer_address.country,
                    "state": customer_address.state,
                    "cat_regimenfiscal_sat_id": cat_regimenfiscal_sat.cat_regimenfiscal_sat_id,
                    "regimenfiscal_sat": cat_regimenfiscal_sat.regimenfiscal_sat,
                    "long_name": cat_regimenfiscal_sat.long_name
                })

            return formatted_results

        query.where(
                or_(
                    func.upper(Customers.name).contains(f"%{name.upper()}%"),
                    func.upper(Customers.rfc).contains(f"%{name.upper()}%"),
                    func.upper(Customers.short_name).contains(f"%{name.upper()}%"),
                    func.upper(CustomerAddress.street).contains(f"%{name.upper()}%"),
                    func.upper(CustomerAddress.zip_code).contains(f"%{name.upper()}%"),
                    func.upper(CustomerAddress.locality).contains(f"%{name.upper()}%"),
                    func.upper(CustomerAddress.borough).contains(f"%{name.upper()}%"),
                    func.upper(CustomerAddress.state).contains(f"%{name.upper()}%"),
                    func.upper(CustomerAddress.country).contains(f"%{name.upper()}%"),
                    func.upper(CatRegimenfiscalSat.regimenfiscal_sat).contains(f"%{name.upper()}%"),
                    func.upper(CatRegimenfiscalSat.short_name).contains(f"%{name.upper()}%"),
                    func.upper(CatRegimenfiscalSat.name).contains(f"%{name.upper()}%"),
                    func.upper(CatRegimenfiscalSat.long_name).contains(f"%{name.upper()}%")
                )
            ).order_by(Customers.name).limit(5)
        results = self.session_manager.session.exec(query).all()

        formatted_results = []
        for customer, customer_name, customer_address, cat_regimenfiscal_sat in results:
            full_address = ", ".join(filter(None, [
                customer_address.street if customer_address else None,
                customer_address.outdoor_number if customer_address else None,
                customer_address.indoor_number if customer_address else None,
                customer_address.neighborhood if customer_address else None,
                customer_address.zip_code if customer_address else None,
                customer_address.country if customer_address else None,
                customer_address.locality if customer_address else None,
                customer_address.borough if customer_address else None,
                customer_address.state if customer_address else None
            ]))

            formatted_results.append({
                "customer_id": str(customer.customer_id),
                "name": customer.name,
                "customer_name_id": str(customer_name.customer_name_id) if customer_name else None,
                "customer_name": customer_name.customer_name if customer_name else None,
                "rfc": customer_name.rfc if customer_name else None,
                "customer_address_id": str(customer_address.customer_address_id) if customer_address else None,
                "full_address": full_address if full_address.strip() else None,
                "street": customer_address.street if customer_address else None,
                "zip_code": customer_address.zip_code if customer_address else None,
                "locality": customer_address.locality if customer_address else None,
                "borough": customer_address.borough if customer_address else None,
                "outdoor_number": customer_address.outdoor_number if customer_address else None,
                "indoor_number": customer_address.indoor_number if customer_address else None,
                "neighborhood": customer_address.neighborhood if customer_address else None,
                "country": customer_address.country if customer_address else None,
                "state": customer_address.state if customer_address else None,
                "cat_regimenfiscal_sat_id": str(cat_regimenfiscal_sat.cat_regimenfiscal_sat_id) if cat_regimenfiscal_sat else None,
                "regimenfiscal_sat": cat_regimenfiscal_sat.regimenfiscal_sat if cat_regimenfiscal_sat else None,
                "long_name": cat_regimenfiscal_sat.long_name if cat_regimenfiscal_sat else None
            })

        return formatted_results
        
    def get_customers_complete_data_by_filters(
        self,
        rfc: str = None,
        zip_code: str = None,
        customer_name: str = None
    ):
        try:
            stmt = (
                select(
                    SharedCustomers.object_status_id,
                    SharedCustomers.reference_key,
                    CustomerNames.customer_name.label("name"),
                    Customers.customer_id,
                    Customers.short_name,
                    Customers.cie_sap,
                    CustomerNames.customer_name_id,
                    CustomerNames.customer_name.label("customer_name"),
                    CustomerNames.rfc,
                    CustomerAddress.street,
                    CustomerAddress.indoor_number,
                    CustomerAddress.customer_address_id,
                    CustomerAddress.outdoor_number,
                    CatCountries.short_name.label("country"),
                    CatCountries.sat_key,
                    CatStates.name.label("state"),
                    CatCities.name.label("city"),
                    CatMunicipalities.name.label("municipality"),
                    CatZips.zip_code,
                    CatNeighborhoods.name.label("neighborhood"),
                    CatRegimenfiscalSat.regimenfiscal_sat.label("regimen_fiscal"),
                    CatRegimenfiscalSat.cat_regimenfiscal_sat_id,
                    CatRegimenfiscalSat.regimenfiscal_sat,
                    CustomerAccounts.account_sap_final.label("account_sap"),
                    CustomerAccounts.associated_account,
                    SharedCustomers.subsidiary_id
                )
                .join(SharedCustomers, Customers.customer_id == SharedCustomers.customer_id)
                .join(CustomerNames, Customers.customer_id == CustomerNames.customer_id)
                .join(CustomerAddress, CustomerNames.customer_name_id == CustomerAddress.customer_name_id)
                .join(CustomerNameRegimenFiscal, CustomerNames.customer_name_id == CustomerNameRegimenFiscal.customer_name_id)
                .join(CatRegimenfiscalSat, CustomerNameRegimenFiscal.cat_regimenfiscal_sat_id == CatRegimenfiscalSat.cat_regimenfiscal_sat_id, isouter=True)
                .join(CatCountries, CustomerAddress.cat_country_id == CatCountries.cat_country_id, isouter=True)
                .join(CatStates, CustomerAddress.cat_state_id == CatStates.cat_state_id, isouter=True)
                .join(CatCities, CustomerAddress.cat_city_id == CatCities.cat_city_id, isouter=True)
                .join(CatMunicipalities, CustomerAddress.cat_municipality_id == CatMunicipalities.cat_municipality_id, isouter=True)
                .join(CatZips, CustomerAddress.cat_zip_id == CatZips.cat_zip_id, isouter=True)
                .join(CatNeighborhoods, CustomerAddress.cat_neighborhood_id == CatNeighborhoods.cat_neighborhood_id, isouter=True)
                .join(CustomerAccounts, Customers.customer_id == CustomerAccounts.customer_id, isouter=True)
            )

            filters = []

            if rfc and customer_name:
                 filters.append(
                    and_(
                        func.lower(CustomerNames.rfc) == rfc.lower(),
                        func.lower(CustomerNames.customer_name) == customer_name.lower()
                    )
                )
            elif rfc:   
                filters.append(func.lower(CustomerNames.rfc) == rfc.lower())
            elif customer_name:
                filters.append(func.lower(CustomerNames.customer_name) == customer_name.lower())

            if zip_code:
                filters.append(CatZips.zip_code == zip_code)

            if filters:
                stmt = stmt.where(and_(*filters))

            stmt = stmt.order_by(Customers.customer_id.asc())

            result = self.session_manager.session.exec(stmt).mappings().first()
            return dict(result) if result else None

        except Exception as e:
            return []

    def get_customers_complete_data_by_filters(
        self,
        rfc: str = None,
        zip_code: str = None,
        customer_name: str = None,
    ):
        try:
            stmt = (
                select(
                    SharedCustomers.object_status_id,
                    SharedCustomers.reference_key,
                    Customers.name,
                    Customers.customer_id,
                    Customers.short_name,
                    Customers.cie_sap,
                    CustomerNames.customer_name_id,
                    CustomerNames.customer_name,
                    CustomerNames.rfc,
                    CustomerAddress.street,
                    CustomerAddress.indoor_number,
                    CustomerAddress.customer_address_id,
                    CustomerAddress.outdoor_number,
                    CatCountries.short_name.label("country"),
                    CatCountries.sat_key,
                    CatStates.name.label("state"),
                    CatCities.name.label("city"),
                    CatMunicipalities.name.label("municipality"),
                    CatZips.zip_code,
                    CatNeighborhoods.name.label("neighborhood"),
                    CatRegimenfiscalSat.regimenfiscal_sat.label("regimen_fiscal"),
                    CatRegimenfiscalSat.cat_regimenfiscal_sat_id,
                    CatRegimenfiscalSat.regimenfiscal_sat,
                    CustomerAccounts.account_sap_final.label("account_sap"),
                    CustomerAccounts.associated_account,
                    SharedCustomers.subsidiary_id
                )
                .join(SharedCustomers, Customers.customer_id == SharedCustomers.customer_id)
                .join(CustomerNames, Customers.customer_id == CustomerNames.customer_id)
                .join(CustomerAddress, CustomerNames.customer_name_id == CustomerAddress.customer_name_id)
                .join(CustomerNameRegimenFiscal, CustomerNames.customer_name_id == CustomerNameRegimenFiscal.customer_name_id)
                .join(CatRegimenfiscalSat, CustomerNameRegimenFiscal.cat_regimenfiscal_sat_id == CatRegimenfiscalSat.cat_regimenfiscal_sat_id, isouter=True)
                .join(CatCountries, CustomerAddress.cat_country_id == CatCountries.cat_country_id, isouter=True)
                .join(CatStates, CustomerAddress.cat_state_id == CatStates.cat_state_id, isouter=True)
                .join(CatCities, CustomerAddress.cat_city_id == CatCities.cat_city_id, isouter=True)
                .join(CatMunicipalities, CustomerAddress.cat_municipality_id == CatMunicipalities.cat_municipality_id, isouter=True)
                .join(CatZips, CustomerAddress.cat_zip_id == CatZips.cat_zip_id, isouter=True)
                .join(CatNeighborhoods, CustomerAddress.cat_neighborhood_id == CatNeighborhoods.cat_neighborhood_id, isouter=True)
                .join(CustomerAccounts, Customers.customer_id == CustomerAccounts.customer_id, isouter=True)
            )

            filters = []

            if rfc and customer_name:
                filters.append(
                    and_(
                        func.lower(CustomerNames.rfc) == rfc.lower(),
                        func.lower(CustomerNames.customer_name) == customer_name.lower()
                    )
                )
            elif rfc:
                filters.append(func.lower(CustomerNames.rfc) == rfc.lower())
            elif customer_name:
                filters.append(func.lower(CustomerNames.customer_name) == customer_name.lower())
            if zip_code:
                filters.append(CatZips.zip_code == zip_code)

            if filters:
                stmt = stmt.where(and_(*filters))

            stmt = stmt.order_by(Customers.customer_id.asc())

            result = self.session_manager.session.exec(stmt).mappings().first()
            return dict(result) if result else None

        except Exception as e:
            return []

    def get_customer_by_id(self, customer_id: str):
        query = select(Customers).where(Customers.customer_id == customer_id)
        return self.session_manager.session.exec(query).one()

    def search_or_list_customers(self, filters: FilterBilling) -> List[dict]:
        query = (
            select(SharedCustomers.object_status_id, 
                   SharedCustomers.reference_key, 
                   Customers.name, 
                   Customers.customer_id, 
                   Customers.short_name, 
                #    Customers.cie_sap, 
                   CustomerNames.customer_name_id, 
                   CustomerNames.long_name.label("customer_name"), 
                   CustomerNames.rfc, 
                   CustomerAddress.street, 
                   CustomerAddress.indoor_number, 
                   CustomerAddress.customer_address_id, 
                   CustomerAddress.outdoor_number, 
                   CatCountries.name.label("country"), 
                   CatCountries.sat_key, 
                   CatStates.name.label("state"), 
                   CatCities.name.label("city"), 
                   CatMunicipalities.name.label("municipality"), 
                   CatZips.zip_code, 
                   CatNeighborhoods.name.label("neighborhood"), 
                   CatRegimenfiscalSat.name.label("regimen_fiscal"), 
                   CatRegimenfiscalSat.cat_regimenfiscal_sat_id, 
                   CatRegimenfiscalSat.regimenfiscal_sat, 
                   CustomerAccounts.account_sap.label("account_sap"), 
                   CustomerAccounts.associated_account)
            .join(SharedCustomers, Customers.customer_id == SharedCustomers.customer_id)
            .join(CustomerNames, (Customers.customer_id == CustomerNames.customer_id) & (CustomerNames.subsidiary_id == SharedCustomers.subsidiary_id) & (CustomerNames.object_status_id == StatusCustomerNames.ACTIVO.value), isouter=True)
            .join(CustomerNamesPreferences, (CustomerNames.customer_name_id == CustomerNamesPreferences.customer_name_id) & (CustomerNamesPreferences.subsidiary_id == SharedCustomers.subsidiary_id), isouter=True)
            .join(CustomerAddress, (CustomerNames.customer_name_id == CustomerAddress.customer_name_id) & (CustomerAddress.object_status_id == CustomerAddressStatus.ACTIVO.value), isouter=True)
            .join(CustomerAddressPreference, (CustomerAddress.customer_address_id == CustomerAddressPreference.customer_address_id) & (CustomerAddressPreference.subsidiary_id == SharedCustomers.subsidiary_id), isouter=True)
            .join(CustomerNameRegimenFiscal, (CustomerNames.customer_name_id == CustomerNameRegimenFiscal.customer_name_id) & (CustomerNameRegimenFiscal.is_preference == 1) & (CustomerNameRegimenFiscal.object_status_id == Generico.ACTIVO.value), isouter=True)
            .join(CatRegimenfiscalSat, CustomerNameRegimenFiscal.cat_regimenfiscal_sat_id == CatRegimenfiscalSat.cat_regimenfiscal_sat_id, isouter=True)
            .join(CatCountries, CustomerAddress.cat_country_id == CatCountries.cat_country_id, isouter=True)
            .join(CatStates, CustomerAddress.cat_state_id == CatStates.cat_state_id, isouter=True)
            .join(CatCities, CustomerAddress.cat_city_id == CatCities.cat_city_id, isouter=True)
            .join(CatMunicipalities, CustomerAddress.cat_municipality_id == CatMunicipalities.cat_municipality_id, isouter=True)
            .join(CatZips, CustomerAddress.cat_zip_id == CatZips.cat_zip_id, isouter=True)
            .join(CatNeighborhoods, CustomerAddress.cat_neighborhood_id == CatNeighborhoods.cat_neighborhood_id, isouter=True)
            .join(CustomerAccounts, Customers.customer_id == CustomerAccounts.customer_id, isouter=True)
            .distinct(Customers.customer_id)
            .order_by(Customers.customer_id, CustomerNames.customer_name_id)
            .where(SharedCustomers.subsidiary_id == filters.subsidiary_id, SharedCustomers.object_status_id.in_(filters.object_status_ids))
            )
        
         # Aplicar límite y ordenamiento
        query = query.limit(filters.max_rows if filters.max_rows else MAX_ROWS )

        if filters.customer_id:
            query  = query.where(SharedCustomers.customer_id == filters.customer_id)
        
        if filters.search_customer:
            query = query.filter(
                or_(
                    func.lower(Customers.name).like(f"%{filters.search_customer.lower()}%"),
                    func.lower(Customers.short_name).like(f"%{filters.search_customer.lower()}%"),
                    func.lower(CustomerNames.rfc).like(f"%{filters.search_customer.lower()}%"),
                    func.lower(cast(CustomerAccounts.account_sap_final, String)).like(f"%{filters.search_customer.lower()}%")
                )
            )
        
        customers_preferences = []
        results = self.session_manager.session.exec(query).all()
        for result in results:
            customers_preferences.append({"customer_id": result.customer_id, "reference_key": result.reference_key, "customer_address_id": result.customer_address_id, "customer_name_id": result.customer_name_id, "name": result.name, "short_name": result.short_name ,"customer_name": result.customer_name, "rfc": result.rfc, "street": result.street, "neighborhood": result.neighborhood, "outdoor_number": result.outdoor_number ,"zip_code": result.zip_code, "regimen_fiscal": result.regimen_fiscal, "cat_regimenfiscal_sat_id": result.cat_regimenfiscal_sat_id, "regimenfiscal_sat": result.regimenfiscal_sat, "country": result.country, "sat_key": result.sat_key, "state": result.state, "indoor_number": result.indoor_number, "municipality": result.municipality, "city": result.city, "cie_sap": result.account_sap, "object_status_id": result.object_status_id, "account_sap": result.account_sap, "associated_account": result.associated_account }) 
        return customers_preferences

    def get_customers_names_by_id(self, customer_id: str, customer_integration_id: str) -> List[dict[str, str]]:
        # Determinar el modelo, el filtro y los nombres de campo en función de los parámetros
        if customer_id and not customer_integration_id:
            model = CustomerNames
            query_filter = model.customer_id == customer_id
            fields = {
                "id": "customer_id",
                "name_id": "customer_name_id",
                "name": "long_name",
                "rfc": "rfc"
            }
        elif customer_integration_id:
            model = CustomerNamesIntegration
            query_filter = model.customer_integration_id == customer_integration_id
            fields = {
                "id": "customer_integration_id",
                "name_id": "customer_name_integration_id",
                "name": "name",
                "rfc": "rfc"
            }

        query = select(model).where(
            and_(query_filter, model.object_status_id == StatusCustomerNames.ACTIVO.value)
        )

        # Ejecutar la consulta y transformar los resultados
        results = self.session_manager.session.exec(query).all()
        return [
            {
                "customer_id": getattr(result, fields["id"]),
                "customer_name_id": getattr(result, fields["name_id"]),
                "customer_name": getattr(result, fields["name"]),
                "rfc": getattr(result, fields["rfc"])
            }
            for result in results
        ]

    def get_addresses_by_customer_name_id(self, customer_name_id: str, customer_name_integration_id: str) -> List[dict]:
        if customer_name_id and not customer_name_integration_id:
            model = CustomerAddress
            query_filter = model.customer_name_id == customer_name_id
            fields = {
                "id": "customer_address_id",
                "street": "street",
                "zip_code": "zip_code",
                "locality": "locality",
                "borough": "borough",
                "outdoor_number": "outdoor_number",
                "indoor_number": "indoor_number",
                "neighborhood": "neighborhood",
                "country": "country",
                "state": "state",
                "sat_key": "sat_key"
            }
        elif customer_name_integration_id:
            model = CustomerAddressIntegration
            query_filter = model.customer_name_integration_id == customer_name_integration_id
            fields = {
                "id": "customer_address_integration_id",
                "street": "street",
                "zip_code": "zip_code",
                "locality": "locality",
                "borough": "borough",
                "outdoor_number": "numoutside",
                "indoor_number": "numinside",
                "neighborhood": "neighborhood",
                "country": "country",
                "state": "state",
                "sat_key": "sat_key"
            }
        query = select(
                            getattr(model, fields["id"]),
                            getattr(model, fields["street"]).label("street"),
                            getattr(model, fields["outdoor_number"]),
                            getattr(model, fields["indoor_number"]),
                            CatCountries.name.label("country"),
                            CatCountries.sat_key,
                            CatStates.name.label("state"),
                            CatCities.name.label("borough"),
                            CatMunicipalities.name.label("locality"),
                            CatZips.zip_code.label("zip_code"),
                            CatNeighborhoods.name.label("neighborhood")
                        ).join(CatCountries, model.cat_country_id == CatCountries.cat_country_id, isouter=True).join(CatStates, model.cat_state_id == CatStates.cat_state_id, isouter=True).join(CatCities, model.cat_city_id == CatCities.cat_city_id, isouter=True).join(CatMunicipalities, model.cat_municipality_id == CatMunicipalities.cat_municipality_id, isouter=True).join(CatZips, model.cat_zip_id == CatZips.cat_zip_id, isouter=True).join(CatNeighborhoods, model.cat_neighborhood_id == CatNeighborhoods.cat_neighborhood_id, isouter=True).where(
            and_(query_filter, model.object_status_id == CustomerAddressStatus.ACTIVO.value)
        )

        results = self.session_manager.session.exec(query).all()
        return [
            {
                "customer_address_id": getattr(result, fields["id"]),
                "street": getattr(result, fields["street"]),
                "zip_code": getattr(result, fields["zip_code"]),
                "locality": getattr(result, fields["locality"]),
                "borough": getattr(result, fields["borough"]),
                "outdoor_number": getattr(result, fields["outdoor_number"]),
                "indoor_number": getattr(result, fields["indoor_number"]),
                "neighborhood": getattr(result, fields["neighborhood"]),
                "country": getattr(result, fields["country"]),
                "state": getattr(result, fields["state"]),
                "sat_key": getattr(result, fields["sat_key"]),
            }
            for result in results
        ]

    def get_customer_regimen_fiscal_by_customer_name_id(self, customer_name_id: str, customer_name_integration_id: str) -> List[dict]:
        if customer_name_id and not customer_name_integration_id:
            model = CustomerNameRegimenFiscal
            query_filter = model.customer_name_id == customer_name_id
            fields = {
                "id": "cat_regimenfiscal_sat_id",
                "regimenfiscal_sat": "regimenfiscal_sat",
                "regimen_fiscal": "regimen_fiscal",
            }
        elif customer_name_integration_id:
            model = CustomerNamesRegimenIntergation
            query_filter = model.customer_name_integration_id == customer_name_integration_id
            fields = {
                "id": "cat_regimenfiscal_sat_id",
                "regimenfiscal_sat": "regimenfiscal_sat",
                "regimen_fiscal": "regimen_fiscal",
            }
        query = select(
                    model.cat_regimenfiscal_sat_id.label("cat_regimenfiscal_sat_id"),
                    CatRegimenfiscalSat.regimenfiscal_sat.label("regimenfiscal_sat"),
                    CatRegimenfiscalSat.name.label("regimen_fiscal")
                ).select_from(model).join(CatRegimenfiscalSat, model.cat_regimenfiscal_sat_id == CatRegimenfiscalSat.cat_regimenfiscal_sat_id).where(query_filter)

        results = self.session_manager.session.exec(query).all()
        return [
            {
                "cat_regimenfiscal_sat_id": getattr(result, fields["id"]),
                "regimenfiscal_sat": getattr(result, fields["regimenfiscal_sat"]),
                "regimen_fiscal": getattr(result, fields["regimen_fiscal"]),
            }
            for result in results
        ]

    def get_credit_days(self, customer_id, subsidiary_id):
        query = select(
            SubsidiaryCustomerCreditDays.credit_days
        ).join(
            Customers, 
            and_(
                Customers.cat_customer_classification_id == SubsidiaryCustomerCreditDays.cat_customer_classification_id,
                SubsidiaryCustomerCreditDays.subsidiary_id == subsidiary_id
            )
        ).where(
            Customers.customer_id == customer_id
        )

        try:
            results = self.session_manager.session.exec(query).one()
        except NoResultFound:
            results = 0

        return results

    def get_customer_blocking_date(self, customer_id, subsidiary_id):
        query = select(
            SubsidiaryCustomerClassBlockDays.block_days.label("block_days"),
            Customers.customer_diamond.label("is_diamond"),
            SubsidiaryCustomerClassBlockDays.customer_diamond_days.label("diamond_days")
        ).join(
            Customers,
            and_(
                Customers.cat_customer_classification_id == SubsidiaryCustomerClassBlockDays.cat_customer_classification_id,
                SubsidiaryCustomerClassBlockDays.subsidiary_id == subsidiary_id
            )
        ).where(
            Customers.customer_id == customer_id
        )

        try:
            results = self.session_manager.session.exec(query).one()
        except NoResultFound:
            results = [0, 0, 0]

        return results

    def update_customer(self, data: Customers):
        query = select(Customers).where(Customers.customer_id == data.customer_id)
        exists_customer = self.session_manager.session.exec(query).one_or_none()
        if not exists_customer:
            raise Exception(f"El cliente no existe")

        query = update(Customers).where(Customers.customer_id == data.customer_id).values(
            name = data.name,
            short_name = data.short_name,
            long_name = data.long_name,
            rfc = data.rfc,
            zip_code = data.zip_code,
            sap_reference = data.sap_reference,
            cie_sap = data.cie_sap,
            subsidiary_id = data.subsidiary_id,
            cat_customer_classification_id = data.cat_customer_classification_id,
            customer_diamond = data.customer_diamond == 1,
            customer_number = data.customer_number,
            updated_by = data.updated_by,
            updated_at = data.updated_at,
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush() 

    def get_customers_view_list(self, filter):

        columns = [
            "object_status_id", "subsidiary_id", "name",
            "customer_id", "customer_integration_id", "short_name",
            "cie_sap", "customer_name_id", "customer_name",
            "rfc", "street", "indoor_number", "customer_address_id",
            "outdoor_number", "country", "state", "city", "municipality",
            "zip_code", "neighborhood", "regimen_fiscal", 
            "cat_regimenfiscal_sat_id", "regimenfiscal_sat",
        ]

        query = select(*(column(col) for col in columns)).select_from(
            text(f'"{SCHEMA_BILLING}".customers_view')
        )

        if filter.subsidiary_id:
            query = query.where(column("subsidiary_id") == filter.subsidiary_id)

        if filter.name:
            query = query.where(
                or_(
                    func.upper(column("name")).like(f"%{filter.name.upper()}%"),
                    func.upper(column("short_name")).like(f"%{filter.name.upper()}%"),
                    func.upper(column("customer_name")).like(
                        f"%{filter.name.upper()}%"
                    ),
                    func.upper(column("rfc")).like(f"%{filter.name.upper()}%"),
                )
            )

        query = query.limit(MAX_ROWS)

        results = self.session_manager.session.exec(query).all()

        results_view = [{col: getattr(row, col) for col in columns} for row in results]

        return results_view

    def get_customer_integration_list(self, filter_customer):
        
        columns = [
            "customer_id","customer_id_principal","customer_integration_id", "name",
            "short_name", "short_name_principal", "cie_sap","subsidiary_id", "object_status_id", 
            "customer_name_integration_id", "customer_name", "rfc", "regimen_fiscal", 
            "cat_regimenfiscal_sat_id", "country", "state", "city", "municipality","zip_code",
            "neighborhood", "outdoor_number", "indoor_number", "sat_key", "reference_key", "regimenfiscal_sat", "customer_address_id", "street"
        ]

        if filter_customer.action_type:
            columns =[
                "customer_id","customer_id_principal","customer_integration_id", "name",
                "short_name", "short_name_principal", "reference_key"
            ]

        query = (
            select(
                CustomersIntegration.customer_id,
                func.coalesce(CustomersIntegration.customer_integration_id, CustomersIntegration.customer_id).label("customer_id_principal"),
                CustomersIntegration.customer_integration_id,
                func.coalesce(CustomersIntegration.name, CustomerNamesIntegration.name).label("name"),
                func.coalesce(CustomersIntegration.short_name, CustomerNamesIntegration.short_name).label("short_name"),
                CustomersIntegration.short_name.label("short_name_principal"),
                CustomerAccountsIntegration.account_sap_final.label("cie_sap"),
                SharedCustomersIntegration.subsidiary_id,
                SharedCustomersIntegration.object_status_id,
                SharedCustomersIntegration.reference_key,
                CustomerNamesIntegration.customer_name_integration_id,
                CustomerNamesIntegration.name.label("customer_name"),
                CustomerNamesIntegration.rfc,
                CatRegimenfiscalSat.name.label("regimen_fiscal"),
                CatRegimenfiscalSat.cat_regimenfiscal_sat_id,
                CatRegimenfiscalSat.regimenfiscal_sat,
                CatCountries.name.label("country"),
                CatCountries.sat_key,
                CatStates.name.label("state"),
                CatCities.name.label( "city"),
                CatMunicipalities.name.label( "municipality"),
                CustomerAddressIntegration.numinside.label("indoor_number"),
                CustomerAddressIntegration.customer_address_integration_id.label("customer_address_id"),
                CustomerAddressIntegration.numoutside.label("outdoor_number"),
                CustomerAddressIntegration.street,
                CatZips.zip_code.label("zip_code"),
                CatNeighborhoods.name.label("neighborhood")
            )
            .join(
                SharedCustomersIntegration, 
                and_(
                    SharedCustomersIntegration.customer_integration_id == CustomersIntegration.customer_integration_id,
                    SharedCustomersIntegration.subsidiary_id == filter_customer.subsidiary_id
                    )
            )
            .join(
                CustomerNamesIntegrationPreferences,
                CustomerNamesIntegrationPreferences.customer_integration_id == SharedCustomersIntegration.customer_integration_id
            )
            .join(
                CustomerNamesIntegration, 
                and_(
                    CustomerNamesIntegration.customer_name_integration_id == CustomerNamesIntegrationPreferences.customer_name_integration_id,
                    CustomerNamesIntegration.subsidiary_id == filter_customer.subsidiary_id,
                    CustomerNamesIntegration.object_status_id == StatusCustomerNames.ACTIVO.value
                )
            )
            .join(
                CustomerNamesRegimenIntergation,
                and_(CustomerNamesRegimenIntergation.customer_name_integration_id == CustomerNamesIntegration.customer_name_integration_id,
                     CustomerNamesRegimenIntergation.is_preference== True)
            )
            .join(
                CatRegimenfiscalSat,
                CatRegimenfiscalSat.cat_regimenfiscal_sat_id == CustomerNamesRegimenIntergation.cat_regimenfiscal_sat_id
            )
            .join(
                CustomerAddressIntegrationPreference,
                and_(
                    CustomerAddressIntegrationPreference.customer_name_integration_id == CustomerNamesIntegration.customer_name_integration_id,
                    CustomerAddressIntegrationPreference.subsidiary_id == filter_customer.subsidiary_id
                    )
            )
            .join(
                CustomerAddressIntegration,
                and_(
                    CustomerAddressIntegration.customer_address_integration_id == CustomerAddressIntegrationPreference.customer_address_integration_id,
                    CustomerAddressIntegration.object_status_id == CustomerAddressStatus.ACTIVO.value)
            )
            .join(
                CustomerAccountsIntegration,
                CustomerAccountsIntegration.customer_integration_id == SharedCustomersIntegration.customer_integration_id, isouter=True
            )
            .join(
                CatCountries, CatCountries.cat_country_id == CustomerAddressIntegration.cat_country_id, isouter=True
            ).
            join(
                CatStates, CatStates.cat_state_id == CustomerAddressIntegration.cat_state_id, isouter=True
            )
            .join(
                CatCities, CatCities.cat_city_id == CustomerAddressIntegration.cat_city_id, isouter=True
            )
            .join(
                CatMunicipalities,
                CatMunicipalities.cat_municipality_id == CustomerAddressIntegration.cat_municipality_id,
                isouter=True
            )
            .join(
                CatZips, CatZips.cat_zip_id == CustomerAddressIntegration.cat_zip_id, isouter=True
            )
            .join(
                CatNeighborhoods, CatNeighborhoods.cat_neighborhood_id == CustomerAddressIntegration.cat_neighborhood_id, isouter=True
            )
        )

        query = query.where(SharedCustomersIntegration.object_status_id.in_(filter_customer.object_status_ids))
        query = query.where(CustomersIntegration.customer_id.isnot(None))

        if filter_customer.subsidiary_id:
            query = query.where(SharedCustomersIntegration.subsidiary_id == filter_customer.subsidiary_id)

        if len(filter_customer.customers_ids) > 0:
            if len(filter_customer.customers_ids) == 1 and filter_customer.customers_ids[0] != '':
                query = query.where(CustomersIntegration.customer_id.in_(filter_customer.customers_ids))
        
        if filter_customer.name:
            query = query.where(
                or_(
                    func.upper(CustomerNamesIntegration.name).like(f"%{filter_customer.name.upper()}%"),
                    func.upper(CustomerNamesIntegration.short_name).like(f"%{filter_customer.name.upper()}%"),
                    func.upper(CustomerNamesIntegration.rfc).like(f"%{filter_customer.name.upper()}%"),
                    func.upper(cast(CustomerAccountsIntegration.account_sap_final, String)).like(f"%{filter_customer.name.upper()}%")
                )
            )

        query = query.limit(MAX_ROWS)

        results = self.session_manager.session.exec(query).all()

        results_view = [{col: getattr(row, col) for col in columns} for row in results]

        return results_view


    def get_customers_data_by_short_name(self, filter):
        use_outer_join = bool(filter.cp and filter.cp.strip())

        subquery_customers = self.get_customers_for_batch()
        final_query = subquery_customers.alias("final_query_alias")
        
        conditions = [
            final_query.c.clave_corta == filter.short_name,
            func.replace(final_query.c.rfc, '-', '') == filter.rfc.replace("-", "")
        ]

        if use_outer_join:
            conditions.append(final_query.c.zip_code == filter.cp.strip())

        filtered_query = (
            select(final_query)
            .where(*conditions)
            .limit(1)
        )

        final_result = self.session_manager.session.execute(filtered_query).fetchall()
        
        if not final_result:
            return final_result

        formatted_companies = []
        for column in final_result:
            if column:
                formatted_companies.append({
                    "clave_corta": column[0],
                    "customer_principal": str(column[1]),
                    "customer_id": str(column[2]),
                    "customer_name": column[5],
                    "rfc": column[6],
                    "customer_address_id": str(column[7]),
                    "street": column[8],
                    "indoor_number": str(column[9]),
                    "outdoor_number": str(column[10]),
                    "country": column[11],
                    "sat_key": column[12],
                    "state": column[13],
                    "city": column[14],
                    "municipality": column[15],
                    "zip_code": column[16],
                    "neighborhood": column[17],
                    "regimen_fiscal": column[18],
                    "cat_regimenfiscal_sat_id": str(column[19]),
                    "regimenfiscal_sat": column[20],
                    "locality": column[20],
                    "cie_sap": column[20],
                    "borough": column[21]
                })

        return final_result[0]

    def get_customers_for_batch(self):

        row_number = func.row_number().over(
            partition_by=CustomerAddress.customer_name_id,
            order_by=case(
                (CustomerAddressPreference.customer_address_id.isnot(None), 0),
                else_=1
            )
        ).label("rn")

        row_number_rs = func.row_number().over(
            partition_by=CustomerNames.customer_id,
            order_by=case(
                (CustomerNamesPreferences.customer_name_id.isnot(None), 0),
                else_=1
            )
        ).label("rn")

        cte_query_rs = (
            select(
                CustomerNames,  # esto selecciona todas las columnas de CustomerName
                CustomerNamesPreferences.customer_name_id.label("es_preferente"),
                row_number_rs
            )
            .select_from(CustomerNames)
            .outerjoin(
                CustomerNamesPreferences,
                and_(
                    CustomerNames.customer_name_id == CustomerNamesPreferences.customer_name_id,
                    CustomerNames.subsidiary_id == CustomerNamesPreferences.subsidiary_id
                )
            )
            .where(CustomerNames.object_status_id == StatusCustomerNames.ACTIVO.value)
        )

        cte_query_d = (select(
            CustomerAddress.customer_address_id,
            CustomerAddress.customer_name_id,
            CustomerAddress.street,
            CustomerAddress.indoor_number,
            CustomerAddress.outdoor_number,
            CustomerAddress.locality,
            CustomerAddress.borough,
            CustomerAddress.cat_country_id,
            CustomerAddress.cat_state_id,
            CustomerAddress.cat_city_id,
            CustomerAddress.cat_municipality_id,
            CustomerAddress.cat_zip_id,
            CustomerAddress.cat_neighborhood_id,
            CustomerAddressPreference.customer_address_id.label("es_preferente"),
            row_number
        ).select_from(CustomerAddress)
        .outerjoin(
                CustomerAddressPreference,
                and_(
                    CustomerAddressPreference.customer_address_id == CustomerAddress.customer_address_id,
                CustomerAddressPreference.subsidiary_id == CustomerAddress.subsidiary_id
                )
        )
        .where(
            CustomerAddress.object_status_id == CustomerAddressStatus.ACTIVO.value
        ))

        direcciones_con_prioridad = cte_query_d.cte("direcciones_con_prioridad")
        razon_social = cte_query_rs.cte("razon_social")

        query_customers = (
            select(
                Customers.short_name.label("clave_corta"),
                Customers.customer_id.label("customer_principal"),
                Customers.customer_id,
                razon_social.c.customer_name_id,
                razon_social.c.customer_name,
                razon_social.c.rfc,
                direcciones_con_prioridad.c.customer_address_id,
                direcciones_con_prioridad.c.street,
                direcciones_con_prioridad.c.indoor_number,
                direcciones_con_prioridad.c.outdoor_number,
                CatCountries.short_name.label("country"),
                CatCountries.sat_key,
                CatStates.name.label("state"),
                CatCities.name.label("city"),
                CatMunicipalities.name.label("municipality"),
                CatZips.zip_code,
                CatNeighborhoods.name.label("neighborhood"),
                CatRegimenfiscalSat.name.label("regimen_fiscal"),
                CatRegimenfiscalSat.cat_regimenfiscal_sat_id,
                CatRegimenfiscalSat.regimenfiscal_sat,
                direcciones_con_prioridad.c.locality,
                Customers.cie_sap,
                direcciones_con_prioridad.c.borough
            )
            .join(SharedCustomers, SharedCustomers.customer_id == Customers.customer_id)
            .join(razon_social, 
                and_(
                    razon_social.c.customer_id == Customers.customer_id, 
                    razon_social.c.subsidiary_id == SharedCustomers.subsidiary_id,
                ), isouter=True
            )
            .join(direcciones_con_prioridad, 
                direcciones_con_prioridad.c.customer_name_id == razon_social.c.customer_name_id, isouter=True
            )
            .join(CustomerNameRegimenFiscal, 
                and_(
                    CustomerNameRegimenFiscal.customer_name_id == razon_social.c.customer_name_id,
                    CustomerNameRegimenFiscal.is_preference == True,
                    CustomerNameRegimenFiscal.object_status_id == Generico.ACTIVO.value
                ), isouter=True
            )
            .join(CatRegimenfiscalSat, CustomerNameRegimenFiscal.cat_regimenfiscal_sat_id == CatRegimenfiscalSat.cat_regimenfiscal_sat_id, isouter=True)
            .join(CatCountries, direcciones_con_prioridad.c.cat_country_id == CatCountries.cat_country_id, isouter=True)
            .join(CatStates, direcciones_con_prioridad.c.cat_state_id == CatStates.cat_state_id, isouter=True)
            .join(CatCities, direcciones_con_prioridad.c.cat_city_id == CatCities.cat_city_id, isouter=True)
            .join(CatMunicipalities, direcciones_con_prioridad.c.cat_municipality_id == CatMunicipalities.cat_municipality_id, isouter=True)
            .join(CatZips, direcciones_con_prioridad.c.cat_zip_id == CatZips.cat_zip_id, isouter=True)
            .join(CatNeighborhoods, direcciones_con_prioridad.c.cat_neighborhood_id == CatNeighborhoods.cat_neighborhood_id, isouter=True)
            .join(CustomerAccounts, Customers.customer_id == CustomerAccounts.customer_id, isouter=True)
            .where(SharedCustomers.subsidiary_id == Subsidiaries.NACIONAL.value, 
                or_(
                    SharedCustomers.object_status_id == StatusClient.ACTIVO.value, 
                    SharedCustomers.object_status_id == StatusClient.PROSPECTO.value
                )
            )
            .order_by(razon_social.c.rn, direcciones_con_prioridad.c.rn, CatZips.zip_code)
        )

        return query_customers.subquery()

    def get_customer_integration_for_batch(self):
        query_customers_integration = (
            select(
                CustomersIntegration.short_name.label("clave_corta"),
                CustomersIntegration.customer_integration_id.label("customer_principal"),
                CustomersIntegration.customer_id,
                CustomersIntegration.customer_integration_id,
                CustomerNamesIntegration.customer_name_integration_id.label("customer_name_id"),
                CustomerNamesIntegration.name.label("customer_name"),
                CustomerNamesIntegration.rfc,
                CustomerAddressIntegration.customer_address_integration_id.label("customer_address_id"),
                CustomerAddressIntegration.street,
                CustomerAddressIntegration.indoor_number,
                CustomerAddressIntegration.outdoor_number,
                CatCountries.short_name.label("country"),
                CatCountries.sat_key,
                CatStates.name.label("state"),
                CatCities.name.label("city"),
                CatMunicipalities.name.label("municipality"),
                CatZips.zip_code,
                CatNeighborhoods.name.label("neighborhood"),
                CatRegimenfiscalSat.name.label("regimen_fiscal"),
                CatRegimenfiscalSat.cat_regimenfiscal_sat_id,
                CatRegimenfiscalSat.regimenfiscal_sat,
                CustomerAddressIntegration.locality,
                literal('').label("cie_sap"),
                CustomerAddressIntegration.borough,
                cast(literal(None), BigInteger).label("rs_pref"),
            )
            .join(
                SharedCustomersIntegration, SharedCustomersIntegration.customer_integration_id == CustomersIntegration.customer_integration_id
            )
            .join(
                CustomerNamesIntegrationPreferences,
                CustomerNamesIntegrationPreferences.customer_integration_id == SharedCustomersIntegration.customer_integration_id
            )
            .join(
                CustomerNamesIntegration, 
                and_(
                    CustomerNamesIntegration.customer_name_integration_id == CustomerNamesIntegrationPreferences.customer_name_integration_id,
                    CustomerNamesIntegration.subsidiary_id == SharedCustomersIntegration.subsidiary_id,
                    CustomerNamesIntegration.object_status_id == StatusCustomerNames.ACTIVO.value
                )
            )
            .join(
                CustomerNamesRegimenIntergation,
                and_(CustomerNamesRegimenIntergation.customer_name_integration_id == CustomerNamesIntegration.customer_name_integration_id,
                     CustomerNamesRegimenIntergation.is_preference== True), isouter=True
            )
            .join(
                CatRegimenfiscalSat,
                CatRegimenfiscalSat.cat_regimenfiscal_sat_id == CustomerNamesRegimenIntergation.cat_regimenfiscal_sat_id,  isouter=True
            )
            .join(
                CustomerAccountsIntegration,
                CustomerAccountsIntegration.customer_integration_id == SharedCustomersIntegration.customer_integration_id, isouter=True
            )
            .join(
                CustomerAddressIntegrationPreference,
                and_(
                    CustomerAddressIntegrationPreference.customer_name_integration_id == CustomerNamesIntegration.customer_name_integration_id,
                    CustomerAddressIntegrationPreference.subsidiary_id == SharedCustomersIntegration.subsidiary_id
                    ), isouter=True
            )
            .join(
                CustomerAddressIntegration,
                and_(
                    CustomerAddressIntegration.customer_address_integration_id == CustomerAddressIntegrationPreference.customer_address_integration_id,
                    CustomerAddressIntegration.object_status_id == CustomerAddressStatus.ACTIVO.value), isouter=True
            )
            .join(
                CatCountries, CatCountries.cat_country_id == CustomerAddressIntegration.cat_country_id, isouter=True
            ).
            join(
                CatStates, CatStates.cat_state_id == CustomerAddressIntegration.cat_state_id, isouter=True
            )
            .join(
                CatCities, CatCities.cat_city_id == CustomerAddressIntegration.cat_city_id, isouter=True
            )
            .join(
                CatMunicipalities,
                CatMunicipalities.cat_municipality_id == CustomerAddressIntegration.cat_municipality_id,
                isouter=True
            )
            .join(
                CatZips, CatZips.cat_zip_id == CustomerAddressIntegration.cat_zip_id, isouter=True
            )
            .join(
                CatNeighborhoods, CatNeighborhoods.cat_neighborhood_id == CustomerAddressIntegration.cat_neighborhood_id, isouter=True
            )
            .where(SharedCustomersIntegration.subsidiary_id == Subsidiaries.NACIONAL.value, 
                or_(
                    SharedCustomersIntegration.object_status_id == StatusClient.ACTIVO.value, 
                    SharedCustomersIntegration.object_status_id == StatusClient.PROSPECTO.value
                )
            )
        )

        return query_customers_integration.subquery()
    
    def get_customers_with_rfc(self, customers_ids):
        customers_rfc_list = []

        for customer_id in customers_ids:
            query = (
                select(CustomerNames.customer_id, CustomerNames.rfc)
                .where(
                    and_(
                        CustomerNames.customer_id == customer_id,
                        CustomerNames.object_status_id == StatusCustomerNames.ACTIVO.value
                    )
                )
            )

            results = self.session_manager.session.execute(query).all()

            customers_rfc_list.append({
                "customer_id": customer_id,
                "rfcs": [result.rfc for result in results] if results else []
            })

        return customers_rfc_list
    
    def exist_customer_by_short_name(self, name):
        query = (
            select(Customers.customer_id)
            .where(Customers.short_name == name)
        )
        result = self.session_manager.session.execute(query).scalar()
        return result
            
    def searh_customers_for_external_payments(self, search: str, filter: dict, pagination: dict):
        query = (
            select(Customers)
        )

        query = query.where(
            or_(
                func.upper(Customers.name).like(f"%{search.upper()}%"),
                func.upper(Customers.short_name).like(f"%{search.upper()}%"),
                func.upper(Customers.long_name).like(f"%{search.upper()}%"),
                func.upper(Customers.rfc).like(f"%{search.upper()}%"),
            )
        )
        
        if filter.get("subsidiary_id"):
            query = query.where(Customers.subsidiary_id == filter["subsidiary_id"])
            
        if filter.get("object_status_id"):
            query = query.where(Customers.object_status_id == filter["object_status_id"])
            
        if filter.get("object_status_ids"):
            query = query.where(Customers.object_status_id.in_(filter["object_status_ids"]))

        if pagination.get("max_rows"):
            query = query.limit(pagination["max_rows"])
            
        if pagination.get("field_order"):
            field_order = pagination["field_order"]
            order = pagination.get("order", "asc")
            col = getattr(Customers, field_order, None)
            if col:
                if order == "asc":
                    query = query.order_by(col.asc())
                else:
                    query = query.order_by(col.desc())

        if pagination.get("page"):
            page = pagination["page"]
            max_rows = pagination["max_rows"]
            offset = (page - 1) * max_rows
            query = query.offset(offset)            

        rows = self.session_manager.session.exec(query).all()
        return [r.to_dict() for r in rows]
    
    def get_customer_count(self, search: str, filter: dict):
        query = (
            select(func.count(Customers.customer_id))
        )

        if filter.get("subsidiary_id"):
            query = query.where(Customers.subsidiary_id == filter["subsidiary_id"])
            
        if filter.get("object_status_id"):
            query = query.where(Customers.object_status_id == filter["object_status_id"])
            
        if filter.get("object_status_ids"):
            query = query.where(Customers.object_status_id.in_(filter["object_status_ids"]))

        if search:
            query = query.where(
                or_(
                    func.upper(Customers.name).like(f"%{search.upper()}%"),
                    func.upper(Customers.short_name).like(f"%{search.upper()}%"),
                    func.upper(Customers.long_name).like(f"%{search.upper()}%"),
                    func.upper(Customers.rfc).like(f"%{search.upper()}%"),
                )
            )
        
        result = self.session_manager.session.exec(query).one()
                
        return result
    
    def get_customer_stats(self, filter: dict):
        query = (
            select(
                Customers.object_status_id,
                func.count(Customers.customer_id).label("count"),
                func.sum(func.count(Customers.customer_id))
                    .over().label("total")
            )
        )
        
        if filter.get("search"):
            search = filter.get("search")
            query = query.where(
                or_(
                    func.upper(Customers.name).like(f"%{search.upper()}%"),
                    func.upper(Customers.short_name).like(f"%{search.upper()}%"),
                    func.upper(Customers.long_name).like(f"%{search.upper()}%"),
                    func.upper(Customers.rfc).like(f"%{search.upper()}%"),
                )
            )
            
        query = (
            query.where(Customers.object_status_id.in_(filter["object_status_ids"]))
            .group_by(Customers.object_status_id)
        )

        results = self.session_manager.session.exec(query).all()
        
        return [
            {
                "object_status_id": row.object_status_id,
                "count": row.count,
                "total": row.total
            }
            for row in results
        ]


    def get_customer_by_invoice_folio(self, folio: str):
        query = (
            select(Invoices.customer_id, Customers.name, Customers.short_name)
            .join(Customers, Invoices.customer_id == Customers.customer_id)
            .join(InvoiceFixData, InvoiceFixData.invoice_id == Invoices.invoice_id)
            .where(InvoiceFixData.formatted_folio == folio)
        )
        customer_data = self.session_manager.session.exec(query).one_or_none()
        return customer_data
class CustomerNameRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def customer_name_add(self, customer_name: CustomerNames):
        self.session_manager.session.add(customer_name)
        self.session_manager.session.flush()
    
    def customer_name_update(self, customer_name: CustomerNames):
        query = select(CustomerNames).where(CustomerNames.customer_name_id == customer_name.customer_name_id)
        exist_customer_name = self.session_manager.session.exec(query).one_or_none()
        if not exist_customer_name:
            raise Exception("La razon social no existe")
        query = update(CustomerNames).where(CustomerNames.customer_name_id == customer_name.customer_name_id).values(
            customer_id = customer_name.customer_id,
            customer_name = customer_name.customer_name,
            short_name = customer_name.short_name,
            long_name = customer_name.long_name,
            object_status_id = customer_name.object_status_id,
            subsidiary_id = customer_name.subsidiary_id,
            rfc = customer_name.rfc,
            updated_by = customer_name.updated_by,
            updated_at = customer_name.updated_at
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()

class CustomerNameRegimenRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def customer_regimen_add(self, customer_name_regimen: CustomerNameRegimenFiscal):
        self.session_manager.session.add(customer_name_regimen)
        self.session_manager.session.flush()

    def customer_regimen_delete(self, customer_name_id: str):
        query = delete(CustomerNameRegimenFiscal).where(CustomerNameRegimenFiscal.customer_name_id == customer_name_id)
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()

class CustomerAddressRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def customer_address_created_add(self, customer_address: CustomerAddress):
        self.session_manager.session.add(customer_address)
        self.session_manager.session.flush()
        
    def fill_customer_address_name_fields(self, customer_address: CustomerAddress):
        try:
            query = select(CatCountries).where(CatCountries.cat_country_id == customer_address.cat_country_id)
            country = self.session_manager.session.exec(query).one()
            customer_address.country = country.name
        except NoResultFound:
            logger.warning(f"CustomerAddress({customer_address.customer_address_id}): El pais con id {customer_address.cat_country_id} no se encontro")
            customer_address.country = None

        try:
            query = select(CatStates).where(CatStates.cat_state_id == customer_address.cat_state_id)
            state = self.session_manager.session.exec(query).one()
            customer_address.state = state.name
        except NoResultFound:
            logger.warning(f"CustomerAddress({customer_address.customer_address_id}): El estado con id {customer_address.cat_state_id} no se encontro")
            customer_address.state = None

        try:
            query = select(CatCities).where(CatCities.cat_city_id == customer_address.cat_city_id)
            city = self.session_manager.session.exec(query).one()
            customer_address.borough = city.name
        except NoResultFound:
            logger.warning(f"CustomerAddress({customer_address.customer_address_id}): La ciudad con id {customer_address.cat_city_id} no se encontro")
            customer_address.borough = None

        try:
            query = select(CatMunicipalities).where(CatMunicipalities.cat_municipality_id == customer_address.cat_municipality_id)
            municipality = self.session_manager.session.exec(query).one()
            customer_address.locality = municipality.name
        except NoResultFound:
            logger.warning(f"CustomerAddress({customer_address.customer_address_id}): El municipio con id {customer_address.cat_municipality_id} no se encontro")
            customer_address.locality = None

        try:
            query = select(CatZips).where(CatZips.cat_zip_id == customer_address.cat_zip_id)
            zip_code = self.session_manager.session.exec(query).one()
            customer_address.zip_code = zip_code.zip_code
        except NoResultFound:
            logger.warning(f"CustomerAddress({customer_address.customer_address_id}): El codigo postal con id {customer_address.cat_zip_id} no se encontro")
            customer_address.zip_code = None

        try:
            query = select(CatNeighborhoods).where(CatNeighborhoods.cat_neighborhood_id == customer_address.cat_neighborhood_id)
            neighborhood = self.session_manager.session.exec(query).one()
            customer_address.neighborhood = neighborhood.name
        except NoResultFound:
            logger.warning(f"CustomerAddress({customer_address.customer_address_id}): La colonia con id {customer_address.cat_neighborhood_id} no se encontro")
            customer_address.neighborhood = None

        return customer_address

    def customer_address_add(self, customer_address: CustomerAddress):
        registered_addresses = self.session_manager.session.query(func.count(CustomerAddress.customer_address_id)).filter(CustomerAddress.customer_name_id == customer_address.customer_name_id).scalar()
        self.session_manager.session.add(customer_address)
        return registered_addresses == 0
    
    def customer_address_update(self, customer_address: CustomerAddress):
        query = select(CustomerAddress).where(CustomerAddress.customer_address_id == customer_address.customer_address_id)
        exists_customer_address = self.session_manager.session.exec(query).one_or_none()
        if not exists_customer_address:
            raise Exception("La direccion no existe")
        query = update(CustomerAddress).where(CustomerAddress.customer_address_id == customer_address.customer_address_id).values(
            borough = customer_address.borough,
            cat_city_id = customer_address.cat_city_id,
            cat_country_id = customer_address.cat_country_id,
            cat_customer_address_type_id = customer_address.cat_customer_address_type_id,
            cat_municipality_id = customer_address.cat_municipality_id,
            cat_neighborhood_id = customer_address.cat_neighborhood_id,
            cat_region_id = customer_address.cat_region_id,
            cat_state_id = customer_address.cat_state_id,
            cat_zip_id = customer_address.cat_zip_id,
            country = customer_address.country,
            customer_name_id = customer_address.customer_name_id,
            indoor_number = customer_address.indoor_number,
            locality = customer_address.locality,
            neighborhood = customer_address.neighborhood,
            object_status_id = customer_address.object_status_id,
            outdoor_number = customer_address.outdoor_number,
            state = customer_address.state,
            street = customer_address.street,
            subsidiary_id = customer_address.subsidiary_id,
            updated_at = customer_address.updated_at,
            updated_by = customer_address.updated_by,
            zip_code = customer_address.zip_code
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()

class CustomerNamesPreferencesRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
    
    def customer_name_preference_created_add(self, customer_name_preferences: CustomerNamesPreferences):
        self.session_manager.session.add(customer_name_preferences)
        self.session_manager.session.flush()

    def customer_name_preference_add(self, customer_name_preferences: CustomerNamesPreferences):
        query = delete(CustomerNamesPreferences).where(
            and_(
                CustomerNamesPreferences.customer_id == customer_name_preferences.customer_id,
                CustomerNamesPreferences.subsidiary_id == customer_name_preferences.subsidiary_id
            )
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.add(customer_name_preferences)

class CustomerAddressPreferenceRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
        
    def customer_address_preference_created_add(self, customer_address_preference: CustomerAddressPreference):
        self.session_manager.session.add(customer_address_preference)
        self.session_manager.session.flush()

    def customer_adress_preference_add(self, customer_address_preference: CustomerAddressPreference):
        query = delete(CustomerAddressPreference).where(
            and_(
                CustomerAddressPreference.customer_name_id == customer_address_preference.customer_name_id,
                CustomerAddressPreference.subsidiary_id == customer_address_preference.subsidiary_id
            )
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.add(customer_address_preference)


class CustomerAccountRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
    
    def customer_accounts_add(self, customer_account: CustomerAccounts):
        self.session_manager.session.add(customer_account)
        self.session_manager.session.flush()

    def customer_accounts_delete(self, customer_id: str):
        query = delete(CustomerAccounts).where(CustomerAccounts.customer_id == uuid.UUID(customer_id))
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()
        
    def customer_accounts_update(self, customer_id: str, account_sap: str):
        query = (
            update(CustomerAccounts)
            .where(CustomerAccounts.customer_id == uuid.UUID(customer_id))
            .values(account_sap=account_sap, account_sap_final=account_sap)
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()


class SharedCustomerRepository(BaseRepository):
    def __init__(self, session_manager) -> None:
        super().__init__(SharedCustomers, session_manager.session)
        self.session_manager = session_manager.session

    def shared_customer_add(self, shared_customer: SharedCustomers):
        self.session_manager.add(shared_customer)
        self.session_manager.flush()

    def shared_customer_update(self, shared_customer: SharedCustomers):
        query = select(SharedCustomers).where(SharedCustomers.customer_id == shared_customer.customer_id)
        exist_shared_customer = self.session_manager.exec(query).one_or_none()
        if not exist_shared_customer:
            raise Exception("El shared customer no existe")
        query = update(SharedCustomers).where(SharedCustomers.customer_id == shared_customer.customer_id).values(
            shared_customer_id = shared_customer.shared_customer_id,
            customer_id = shared_customer.customer_id,
            subsidiary_id = shared_customer.subsidiary_id,
            reference_key = shared_customer.reference_key,
            object_status_id = shared_customer.object_status_id,
            updated_by = shared_customer.updated_by,
            updated_at = shared_customer.updated_at
        )
        self.session_manager.execute(query)
        self.session_manager.flush()
        
    def update_shared_customers(self, entity_id, shared_customer, email):       
        query = select(SharedCustomers).where(
            SharedCustomers.shared_customer_id == entity_id
        )
        shared_customers = self.session_manager.exec(query).one_or_none()
        
        if shared_customers is not None:
            for key, value in shared_customer.items():
                if value is not None and value != "" and hasattr(shared_customers, key):
                    setattr(shared_customers, key, value)
                    
            shared_customers.updated_at = pendulum.now(TZ)
            shared_customers.updated_by = email 
