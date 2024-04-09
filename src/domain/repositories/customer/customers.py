
from domain.entities.customers.customers import Customers
from domain.entities.customers.customer_address import CustomerAddress
from domain.entities.customers.customer_names import CustomerNames
from domain.entities.customers.customer_name_regimenfiscal import (
    CustomerNameRegimenFiscal,
)
from domain.entities.filter import FilterBilling, UpdateCustomer
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from sqlmodel import func, select
from datetime import datetime
from typing import List, Optional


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
            customer_dict = customer.dict()

            # Obtener y añadir CustomerNames
            query_names = select(CustomerNames).where(
                CustomerNames.customer_id == customer.customer_id
            )
            customer_names = self.session_manager.session.exec(query_names).all()
            customer_dict["customer_names"] = [name.dict() for name in customer_names]

            # Para cada nombre de cliente, obtener y añadir CustomerAddress y CustomerNameRegimenFiscal
            for name in customer_names:
                query_address = select(CustomerAddress).where(
                    CustomerAddress.customer_name_id == name.customer_name_id
                )
                customer_addresses = self.session_manager.session.exec(
                    query_address
                ).all()
                customer_dict.setdefault("customers_address", []).extend(
                    [address.dict() for address in customer_addresses]
                )

                query_regimen = select(CustomerNameRegimenFiscal).where(
                    CustomerNameRegimenFiscal.customer_name_id == name.customer_name_id
                )
                customer_regimen = self.session_manager.session.exec(
                    query_regimen
                ).all()
                customer_dict.setdefault("customer_name_regimenfiscal", []).extend(
                    [regimen.dict() for regimen in customer_regimen]
                )

            result_list.append(customer_dict)

        return result_list

    def apply_customer_filters(self, filters: FilterBilling):
        query = select(Customers)

        if filters.short_name:
            query = query.where(Customers.short_name == filters.short_name)
        if filters.name:
            query = query.where(Customers.name == filters.name)
        if filters.rfc:
            query = query.where(Customers.rfc == filters.rfc)
        if filters.zip_code:
            query = query.where(Customers.zip_code == filters.zip_code)
        if filters.sap_reference:
            query = query.where(Customers.sap_reference == filters.sap_reference)

        return self.session_manager.session.exec(query).all()

    def search_customers(self, name: Optional[str] = None):
        if not name:
            return []

        query = (
            select(Customers)
            .join(CustomerNames)
            .join(CustomerAddress)
            .join(CustomerNameRegimenFiscal)
            .join(CatRegimenfiscalSat)
            .where(
                func.upper(Customers.name).contains(name.upper()) |
                func.upper(Customers.rfc).contains(name.upper()) |
                func.upper(Customers.short_name).contains(name.upper()) |
                func.upper(CustomerAddress.street).contains(name.upper()) |
                func.upper(Customers.zip_code).contains(name.upper()) |
                func.upper(CustomerAddress.country).contains(name.upper()) |
                func.upper(CatRegimenfiscalSat.regimenfiscal_sat).contains(name.upper()) |
                func.upper(CatRegimenfiscalSat.short_name).contains(name.upper()) |
                func.upper(CatRegimenfiscalSat.name).contains(name.upper()) |
                func.upper(CatRegimenfiscalSat.long_name).contains(name.upper())
            )
        )

        customers = self.session_manager.session.exec(query).all()

        for customer in customers:
            # Concatenar los campos de CustomerAddress para obtener la dirección completa
            customer.full_address = ", ".join(
                filter(None, [
                    customer.customer_address.street,
                    customer.customer_address.outdoor_number,
                    customer.customer_address.indoor_number,
                    customer.customer_address.neighborhood,
                    customer.customer_address.zip_code,
                    customer.customer_address.country
                ])
            )

        return customers

    def get_customer_by_id(self, customer_id: str):
        query = select(Customers).where(Customers.customer_id == customer_id)
        return self.session_manager.session.exec(query).one()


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
