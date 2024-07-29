
from sqlalchemy import update
from domain.entities.customers.customers import CustomerAccounts, Customers, SubsidiaryCustomerClassBlockDays, SubsidiaryCustomerCreditDays
from domain.entities.customers.customer_address import CustomerAddress
from domain.entities.customers.customer_names import CustomerNames
from domain.entities.customers.customer_name_regimenfiscal import (
    CustomerNameRegimenFiscal,
)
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
from sqlmodel import func, or_, select, and_
from datetime import datetime
from typing import List, Optional
from collections import defaultdict
from sqlalchemy.orm import selectinload, aliased
from sqlalchemy.orm.exc import NoResultFound

class CustomerRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def customer_add(self, customer: Customers):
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

    def apply_customer_filters(self, search_customer: Optional[str] = None):
        query = select(Customers)

        if search_customer:
            search_pattern = f"%{search_customer.upper()}%"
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
            )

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

    def get_customer_by_id(self, customer_id: str):
        query = select(Customers).where(Customers.customer_id == customer_id)
        return self.session_manager.session.exec(query).one()
    
    def get_standard_customer_data(self, search_customer: Optional[str] = None) -> List[dict]:
        query = select(Customers).options(selectinload(Customers.link_customer_name))
        if search_customer:
            search_pattern = f"%{search_customer.upper()}%"
            query = query.where(
                or_(
                    func.upper(Customers.name).contains(search_pattern),
                    func.upper(Customers.rfc).contains(search_pattern),
                    func.upper(Customers.short_name).contains(search_pattern),
                    func.upper(CustomerAddress.street).contains(search_pattern),
                    func.upper(CustomerAddress.zip_code).contains(search_pattern),
                    func.upper(CustomerAddress.locality).contains(search_pattern),
                    func.upper(CustomerAddress.borough).contains(search_pattern),
                    func.upper(CustomerAddress.state).contains(search_pattern),
                    func.upper(CustomerAddress.country).contains(search_pattern),
                    func.upper(CatRegimenfiscalSat.regimenfiscal_sat).contains(search_pattern),
                    func.upper(CatRegimenfiscalSat.short_name).contains(search_pattern),
                    func.upper(CatRegimenfiscalSat.name).contains(search_pattern),
                    func.upper(CatRegimenfiscalSat.long_name).contains(search_pattern)
                )
            )

        results = self.session_manager.session.exec(query).all()
        return [self.format_customer_data(customer) for customer in results]

    def format_customer_data(self, customer):
        customer_info = {
            "customer_id": str(customer.customer_id),
            "short_name": customer.short_name,
            "name": customer.name,
            "long_name": customer.long_name,
            "rfc": customer.rfc,
            "zip_code": customer.zip_code,
            "sap_reference": customer.sap_reference,
            "cie_sap": customer.cie_sap,
            "subsidiary_id": str(customer.subsidiary_id),
            "object_status_id": str(customer.object_status_id),
            "customer_names": [{
                "customer_name_id": str(name.customer_name_id),
                "customer_name": name.customer_name,
                "rfc": name.rfc,
                "addresses": [{
                    "customer_address_id": str(address.customer_address_id),
                    "full_address": f"{address.street}, {address.zip_code}, {address.locality}",
                    "state": address.state,
                    "street": address.street,
                    "zip_code": address.zip_code,
                    "locality": address.locality,
                    "country": address.country,
                    "outdoor_number": address.outdoor_number,
                    "indoor_number": address.indoor_number,
                    "borough": address.borough
                } for address in name.link_customer_address],
                "regimenfiscales": [{
                    "cat_regimenfiscal_sat_id": str(regimen.cat_regimenfiscal_sat.cat_regimenfiscal_sat_id),
                    "regimenfiscal_sat": regimen.cat_regimenfiscal_sat.regimenfiscal_sat,
                    "short_name": regimen.cat_regimenfiscal_sat.short_name,
                    "name": regimen.cat_regimenfiscal_sat.name,
                    "long_name": regimen.cat_regimenfiscal_sat.long_name
                } for regimen in name.link_customer_name_regimenfiscal]
            } for name in customer.link_customer_name]
        }
        return customer_info

    def format_preferred_customer_data(self, preferred_customer):
        customer, customer_name, regimen_fiscal, customer_address, customer_names_preference, customer_address_preference = preferred_customer
        
        regimen_info = regimen_fiscal if hasattr(regimen_fiscal, 'regimenfiscal_sat') else None

        preferred_customer_info = {
            "name": customer.name if customer else None,
            "customer_name_id": str(customer_name.customer_name_id) if customer_name else None,
            "customer_name": customer_name.customer_name if customer_name else None,
            "rfc": customer_name.rfc if customer_name else None,
            "full_address": f"{customer_address.street}, {customer_address.zip_code}, {customer_address.locality}" if customer_address else None,
            "street": customer_address.street if customer_address else None,
            "zip_code": customer_address.zip_code if customer_address else None,
            "locality": customer_address.locality if customer_address else None,
            "borough": customer_address.borough if customer_address else None,
            "outdoor_number": customer_address.outdoor_number if customer_address else None,
            "indoor_number": customer_address.indoor_number if customer_address else None,
            "neighborhood": customer_address.neighborhood if customer_address else None,
            "country": customer_address.country if customer_address else None,
            "state": customer_address.state if customer_address else None,
            "cat_regimenfiscal_sat_id": str(regimen_info.cat_regimenfiscal_sat_id) if regimen_info else None,
            "regimenfiscal_sat": regimen_info.regimenfiscal_sat if regimen_info else None,
            "long_name": regimen_info.long_name if regimen_info else None
        }
        return preferred_customer_info

    def search_or_list_customers(self, filters: FilterBilling) -> List[dict]:
        ca_subquery = (
            select(CustomerAddress.customer_name_id, CustomerAddress.street, CustomerAddress.customer_address_id, CustomerAddress.neighborhood, CustomerAddress.outdoor_number, CustomerAddress.zip_code)
            .join(CustomerAddressPreference, CustomerAddress.customer_address_id == CustomerAddressPreference.customer_address_id)
            .where(CustomerAddressPreference.subsidiary_id == filters.subsidiary_id)
            .subquery()
        )

        crs_subquery = (
            select(
                CustomerNameRegimenFiscal.customer_name_id,
                CatRegimenfiscalSat.cat_regimenfiscal_sat_id,
                CatRegimenfiscalSat.name.label('regimen_fiscal_name'),
                CatRegimenfiscalSat.regimenfiscal_sat.label('regimen_fiscal_sat')
            )
            .join(CatRegimenfiscalSat, CatRegimenfiscalSat.cat_regimenfiscal_sat_id == CustomerNameRegimenFiscal.cat_regimenfiscal_sat_id)
            .where(CustomerNameRegimenFiscal.is_preference == True)
            .subquery()
        )

        combined_regimenes_subquery = (
            select(
                CustomerNameRegimenFiscal.customer_name_id,
                func.json_build_object(
                    'regimen_fiscal_preference', func.json_build_object(
                        'cat_regimenfiscal_sat_id', crs_subquery.c.cat_regimenfiscal_sat_id,
                        'regimen_fiscal_name', crs_subquery.c.regimen_fiscal_name,
                        'regimen_fiscal_sat', crs_subquery.c.regimen_fiscal_sat
                    ),
                    'all_regimen_fiscals', func.array_agg(
                        func.json_build_object(
                            'regimen_fiscal_sat_id', CatRegimenfiscalSat.cat_regimenfiscal_sat_id,
                            'regimen_fiscal_name', CatRegimenfiscalSat.name,
                            'regimen_fiscal_sat', CatRegimenfiscalSat.regimenfiscal_sat
                        )
                    )
                ).label("regimenes_fiscales")
            )
            .join(crs_subquery, crs_subquery.c.customer_name_id == CustomerNameRegimenFiscal.customer_name_id)
            .join(CatRegimenfiscalSat, CatRegimenfiscalSat.cat_regimenfiscal_sat_id == CustomerNameRegimenFiscal.cat_regimenfiscal_sat_id)
            .group_by(CustomerNameRegimenFiscal.customer_name_id, crs_subquery.c.cat_regimenfiscal_sat_id, crs_subquery.c.regimen_fiscal_name, crs_subquery.c.regimen_fiscal_sat)
            .subquery()
        )

        query = (
            select(
                Customers.customer_id,
                Customers.name,
                Customers.short_name,
                Customers.object_status_id,
                CustomerNames.customer_name_id,
                CustomerNames.rfc,
                CustomerNames.customer_name,
                ca_subquery.c.zip_code,
                ca_subquery.c.street,
                ca_subquery.c.neighborhood,
                ca_subquery.c.outdoor_number,
                ca_subquery.c.customer_address_id,
                combined_regimenes_subquery.c.regimenes_fiscales
            )
            .join(SharedCustomers, SharedCustomers.customer_id == Customers.customer_id)
            .join(CustomerNames, CustomerNames.customer_id == Customers.customer_id)
            .join(CustomerNamesPreferences, CustomerNamesPreferences.customer_name_id == CustomerNames.customer_name_id)
            .outerjoin(ca_subquery, ca_subquery.c.customer_name_id == CustomerNames.customer_name_id)
            .outerjoin(combined_regimenes_subquery, combined_regimenes_subquery.c.customer_name_id == CustomerNames.customer_name_id)
            .where(CustomerNamesPreferences.subsidiary_id == filters.subsidiary_id)
        )

        results = self.session_manager.session.exec(query).all()
        customers_preference = []
        for result in results:
            customers_preference.append({"customer_id": result.customer_id, "customer_address_id": result.customer_address_id, "customer_name_id": result.customer_name_id, "name": result.name, "short_name": result.short_name ,"customer_name": result.customer_name, "rfc": result.rfc, "street": result.street, "neighborhood": result.neighborhood, "outdoor_number": result.outdoor_number ,"zip_code": result.zip_code, "regimenes_fiscales": result.regimenes_fiscales }) 
        return customers_preference
    
    def get_customers_names_by_id(self, customer_id: str) -> List[dict]:
        query = select(CustomerNames).where(CustomerNames.customer_id == customer_id)
        results = self.session_manager.session.exec(query).all()
        customers_names = []
        for result in results:
            customers_names.append({"customer_id": result.customer_id, "customer_name_id": result.customer_name_id ,"customer_name": result.customer_name, "rfc": result.rfc }) 
        return customers_names
    
    def get_addresses_by_customer_name_id(self, customer_name_id: str) -> List[dict]:
        query = select(CustomerAddress).where(CustomerAddress.customer_name_id == customer_name_id)
        results = self.session_manager.session.exec(query).all()
        addresses = []
        for result in results:
            addresses.append({"customer_address_id": result.customer_address_id, "street": result.street, "zip_code": result.zip_code, "locality": result.locality, "borough": result.borough, "outdoor_number": result.outdoor_number, "indoor_number": result.indoor_number, "neighborhood": result.neighborhood, "country": result.country, "state": result.state }) 
        return addresses
    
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
        query = update(Customers).where(Customers.customer_id == data.customer_id).values(
            name = data.name,
            short_name = data.short_name,
            long_name = data.long_name,
            rfc = data.rfc,
            zip_code = data.zip_code,
            object_status_id = data.object_status_id,
            subsidiary_id = data.subsidiary_id,
            created_by = data.created_by,
            updated_by = data.updated_by,
            updated_at = data.updated_at,
            created_at = data.created_at
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush() 
        
class CustomerNameRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def customer_name_add(self, customer_name: CustomerNames):
        self.session_manager.session.add(customer_name)
        self.session_manager.session.flush()
    
    def customer_name_update(self, customer_name: CustomerNames):
        query = update(CustomerNames).where(CustomerNames.customer_name_id == customer_name.customer_name_id).values(
            customer_id = customer_name.customer_id,
            customer_name = customer_name.customer_name,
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

    def customer_regimen_update(self, customer_name_regimen: CustomerNameRegimenFiscal):
        query = update(CustomerNameRegimenFiscal).where(CustomerNameRegimenFiscal.customer_name_id == customer_name_regimen.customer_name_id).values(
            cat_regimenfiscal_sat_id = customer_name_regimen.cat_regimenfiscal_sat_id,
            object_status_id = customer_name_regimen.object_status_id,
            is_preference = customer_name_regimen.is_preference,
            updated_by = customer_name_regimen.updated_by,
            updated_at = customer_name_regimen.updated_at,
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()


class CustomerAddressRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def fill_customer_address_name_fields(self, customer_address: CustomerAddress):
        query = select(CatCountries).where(CatCountries.cat_country_id == customer_address.cat_country_id)
        country = self.session_manager.session.exec(query).one()
        customer_address.country = country.name

        query = select(CatStates).where(CatStates.cat_state_id == customer_address.cat_state_id)
        state = self.session_manager.session.exec(query).one()
        customer_address.state = state.name

        query = select(CatCities).where(CatCities.cat_city_id == customer_address.cat_city_id)
        city = self.session_manager.session.exec(query).one()
        customer_address.borough = city.name

        query = select(CatMunicipalities).where(CatMunicipalities.cat_municipality_id == customer_address.cat_municipality_id)
        municipality = self.session_manager.session.exec(query).one()
        customer_address.locality = municipality.name

        query = select(CatZips).where(CatZips.cat_zip_id == customer_address.cat_zip_id)
        zip_code = self.session_manager.session.exec(query).one()
        customer_address.zip_code = zip_code.zip_code

        query = select(CatNeighborhoods).where(CatNeighborhoods.cat_neighborhood_id == customer_address.cat_neighborhood_id)
        neighborhood = self.session_manager.session.exec(query).one()
        customer_address.neighborhood = neighborhood.name

        return customer_address

    def customer_address_add(self, customer_address: CustomerAddress):
        self.session_manager.session.add(customer_address)
    
    def customer_address_update(self, customer_address: CustomerAddress):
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
            updated_at = customer_address.updated_at,
            updated_by = customer_address.updated_by,
            zip_code = customer_address.zip_code
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()

class CustomerNamesPreferencesRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def customer_name_preference_add(self, customer_name_preferences: CustomerNamesPreferences):
        query = select(CustomerNamesPreferences).where(
            and_(
                CustomerNamesPreferences.customer_name_id == customer_name_preferences.customer_name_id,
                CustomerNamesPreferences.subsidiary_id == customer_name_preferences.subsidiary_id
            )
        )
        exist_customer_name_preference = self.session_manager.session.exec(query).one_or_none()
        if exist_customer_name_preference:
            query = update(CustomerNamesPreferences).where(
                and_(
                    CustomerNamesPreferences.customer_name_id == customer_name_preferences.customer_name_id,
                    CustomerNamesPreferences.subsidiary_id == customer_name_preferences.subsidiary_id
                )
            ).values(
                customer_id = customer_name_preferences.customer_id,
                customer_name_id = customer_name_preferences.customer_name_id,
                subsidiary_id = customer_name_preferences.subsidiary_id,
                updated_by = customer_name_preferences.updated_by,
                updated_at = customer_name_preferences.updated_at
            )
            self.session_manager.session.execute(query)
        else:
            self.session_manager.session.add(customer_name_preferences)

class CustomerAddressPreferenceRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def customer_adress_preference_add(self, customer_address_preference: CustomerAddressPreference):
        query = select(CustomerAddressPreference).where(
            and_(
                CustomerAddressPreference.customer_address_id == customer_address_preference.customer_address_id,
                CustomerAddressPreference.subsidiary_id == customer_address_preference.subsidiary_id
            )
        )
        exist_customer_address_preference = self.session_manager.session.exec(query).one_or_none()
        if exist_customer_address_preference:
            query = update(CustomerAddressPreference).where(
                and_(
                    CustomerAddressPreference.customer_address_id == customer_address_preference.customer_address_id,
                    CustomerAddressPreference.subsidiary_id == customer_address_preference.subsidiary_id
                )
            ).values(
                customer_name_id = customer_address_preference.customer_name_id,
                customer_address_id = customer_address_preference.customer_address_id,
                subsidiary_id = customer_address_preference.subsidiary_id,
                updated_by = customer_address_preference.updated_by,
                updated_at = customer_address_preference.updated_at
            )
            self.session_manager.session.execute(query)
        else:
            self.session_manager.session.add(customer_address_preference)


class CustomerAccountRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
    
    def customer_accounts_add(self, customer_account: CustomerAccounts):
        self.session_manager.session.add(customer_account)

    def customer_accounts_update(self, customer_account: CustomerAccounts):
        query = update(CustomerAccounts).where(CustomerAccounts.customer_account_id == customer_account.customer_account_id).values(
            customer_id = customer_account.customer_id,
            account_group_sap_id = customer_account.account_group_sap_id,
        )
        self.session_manager.session.execute(query)

class SharedCustomerRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def shared_customer_add(self, shared_customer: SharedCustomers):
        self.session_manager.session.add(shared_customer)
        self.session_manager.session.flush()

    def shared_customer_update(self, shared_customer: SharedCustomers):
        query = update(SharedCustomers).where(SharedCustomers.shared_customer_id == shared_customer.shared_customer_id).values(
            customer_id = shared_customer.customer_id,
            subsidiary_id = shared_customer.subsidiary_id,
            object_status_id = shared_customer.object_status_id,
            updated_by = shared_customer.updated_by,
            updated_at = shared_customer.updated_at
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()