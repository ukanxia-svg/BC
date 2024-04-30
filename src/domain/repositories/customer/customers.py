
from domain.entities.customers.customers import Customers
from domain.entities.customers.customer_address import CustomerAddress
from domain.entities.customers.customer_names import CustomerNames
from domain.entities.customers.customer_name_regimenfiscal import (
    CustomerNameRegimenFiscal,
)
from domain.entities.filter import FilterBilling, UpdateCustomer
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.customers.customer_address_preference import CustomerAdressPreference
from domain.entities.customers.customer_names_preference import CustomerNamesPreferences
from sqlmodel import func, or_, select
from datetime import datetime
from typing import List, Optional
from collections import defaultdict

class CustomerRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def customer_add(self, customer: Customers):
        self.session_manager.session.add(customer)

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
                    .join(CatRegimenfiscalSat, CustomerNameRegimenFiscal.regimenfiscal_id == CatRegimenfiscalSat.cat_regimenfiscal_sat_id)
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

        # Aplica filtros solo si search_customer tiene un valor significativo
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
        if not name:
            return []

        query = (
            select(
                Customers, 
                CustomerNames, 
                CustomerAddress, 
                CatRegimenfiscalSat
            )
            .join(CustomerNames, Customers.customer_id == CustomerNames.customer_id, isouter=True)
            .join(CustomerAddress, CustomerNames.customer_name_id == CustomerAddress.customer_name_id, isouter=True)
            .join(CustomerNameRegimenFiscal, CustomerNames.customer_name_id == CustomerNameRegimenFiscal.customer_name_id, isouter=True)
            .join(CatRegimenfiscalSat, CustomerNameRegimenFiscal.regimenfiscal_id == CatRegimenfiscalSat.cat_regimenfiscal_sat_id, isouter=True)
            .where(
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
            )
            .order_by(Customers.name)
        )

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
    
    def search_or_list_customers(self, search_customers: Optional[str] = None) -> List[dict]:
        query = (
            select(
                Customers,
                CustomerNames,
                CustomerAddress,
                CatRegimenfiscalSat,
                CustomerNamesPreferences,
                CustomerAdressPreference
            )
            .join(CustomerNames, Customers.customer_id == CustomerNames.customer_id, isouter=True)
            .join(CustomerAddress, CustomerNames.customer_name_id == CustomerAddress.customer_name_id, isouter=True)
            .join(CustomerNameRegimenFiscal, CustomerNames.customer_name_id == CustomerNameRegimenFiscal.customer_name_id, isouter=True)
            .join(CatRegimenfiscalSat, CustomerNameRegimenFiscal.regimenfiscal_id == CatRegimenfiscalSat.cat_regimenfiscal_sat_id, isouter=True)
            .join(CustomerNamesPreferences, Customers.customer_id == CustomerNamesPreferences.customer_id, isouter=True)
            .join(CustomerAdressPreference, CustomerAddress.customer_address_id == CustomerAdressPreference.customer_address_id, isouter=True)
        )

        if search_customers:
            query = query.where(
                or_(
                    func.upper(Customers.name).contains(f"%{search_customers.upper()}%"),
                    func.upper(Customers.rfc).contains(f"%{search_customers.upper()}%"),
                    func.upper(Customers.short_name).contains(f"%{search_customers.upper()}%"),
                    func.upper(CustomerAddress.street).contains(f"%{search_customers.upper()}%"),
                    func.upper(CustomerAddress.zip_code).contains(f"%{search_customers.upper()}%"),
                    func.upper(CustomerAddress.locality).contains(f"%{search_customers.upper()}%"),
                    func.upper(CustomerAddress.borough).contains(f"%{search_customers.upper()}%"),
                    func.upper(CustomerAddress.state).contains(f"%{search_customers.upper()}%"),
                    func.upper(CustomerAddress.country).contains(f"%{search_customers.upper()}%"),
                    func.upper(CatRegimenfiscalSat.regimenfiscal_sat).contains(f"%{search_customers.upper()}%"),
                    func.upper(CatRegimenfiscalSat.short_name).contains(f"%{search_customers.upper()}%"),
                    func.upper(CatRegimenfiscalSat.name).contains(f"%{search_customers.upper()}%"),
                    func.upper(CatRegimenfiscalSat.long_name).contains(f"%{search_customers.upper()}%")
                )
            )

        results = self.session_manager.session.exec(query).all()

        formatted_results = []
        for result in results:
            customer, customer_name, customer_address, cat_regimenfiscal_sat, customer_name_pref, customer_address_pref = result
            
            customer_dict = next((item for item in formatted_results if item["customer_id"] == str(customer.customer_id)), None)
            if not customer_dict:
                customer_dict = {
                    "customer_id": str(customer.customer_id),
                    "name": customer.name,
                    "created_at": customer.created_at.isoformat() if customer.created_at else None,
                    "updated_at": customer.updated_at.isoformat() if customer.updated_at else None,
                    "customer_names": [],
                    "customer_name_preference": [],
                    "customer_address_preference": []
                }
                formatted_results.append(customer_dict)

            if customer_name:
                customer_name_info = {
                    "customer_name_id": str(customer_name.customer_name_id) if customer_name else None,
                    "customer_name": customer_name.customer_name if customer_name else None,
                    "rfc": customer_name.rfc if customer_name else None,
                    "customers_address": [],
                    "cat_regimenfiscal_sat": []
                }

                if customer_address:
                    customer_name_info["customers_address"].append({
                        "customer_address_id": str(customer_address.customer_address_id) if customer_address else None,
                        "street": customer_address.street if customer_address else None,
                        "zip_code": customer_address.zip_code if customer_address else None,
                        "locality": customer_address.locality if customer_address else None,
                        "borough": customer_address.borough if customer_address else None
                    })

                if cat_regimenfiscal_sat:
                    customer_name_info["cat_regimenfiscal_sat"].append({
                        "cat_regimenfiscal_sat_id": str(cat_regimenfiscal_sat.cat_regimenfiscal_sat_id) if cat_regimenfiscal_sat else None,
                        "regimenfiscal_sat": cat_regimenfiscal_sat.regimenfiscal_sat if cat_regimenfiscal_sat else None,
                        "short_name": cat_regimenfiscal_sat.short_name if cat_regimenfiscal_sat else None,
                        "name": cat_regimenfiscal_sat.name if cat_regimenfiscal_sat else None,
                        "long_name": cat_regimenfiscal_sat.long_name if cat_regimenfiscal_sat else None
                    })

                customer_dict["customer_names"].append(customer_name_info)

            if customer_name_pref:
                customer_dict["customer_name_preference"].append({
                    "customer_id": str(customer.customer_id),
                    "name": customer.name,
                    "customer_name_id": str(customer_name.customer_name_id) if customer_name else None,
                    "customer_name": customer_name.customer_name if customer_name else None,
                    "rfc": customer_name.rfc if customer_name else None,
                })

            if customer_address_pref:
                customer_dict["customer_address_preference"].append({
                    "customer_address_id": str(customer_address.customer_address_id) if customer_address else None,
                    "full_address": customer_address.street + ', ' + customer_address.locality if customer_address else None,
                    "street": customer_address.street if customer_address else None,
                    "zip_code": customer_address.zip_code if customer_address else None,
                    "locality": customer_address.locality if customer_address else None,
                    "borough": customer_address.borough if customer_address else None,
                })

        return formatted_results

class CustomerNameRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def customer_name_add(self, customer_name: CustomerNames):
        self.session_manager.session.add(customer_name)


class CustomerNameRegimenRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def customer_regimen_add(self, customer_name_regimen: CustomerNameRegimenFiscal):
        self.session_manager.session.add(customer_name_regimen)


class CustomerAddressRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def customer_address_add(self, customer_address: CustomerAddress):
        self.session_manager.session.add(customer_address)

class CustomerNamesPreferencesRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def customer_name_preference_add(self, customer_name_preferences: CustomerNamesPreferences):
        self.session_manager.session.add(customer_name_preferences)

class CustomerAddressPreferenceRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def customer_adress_preference_add(self, customer_address_preference: CustomerAdressPreference):
        self.session_manager.session.add(customer_address_preference)