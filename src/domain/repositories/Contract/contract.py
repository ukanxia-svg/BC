from typing import Optional
from sqlmodel import select, and_
from domain.entities.contracts.contracts import Contract
from domain.entities.contracts.balances_contracts import balances_contracts
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat  

from domain.entities.filter import FilterContract


class ContractRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
    
    def search_contract(self, filters: FilterContract):
        query = select(Contract).where(True)

        if filters.customer_id:
            query = query.where(Contract.customer_id == filters.customer_id)
        if filters.contract_year:
            query = query.where(Contract.year == filters.contract_year)

        results = self.session_manager.session.exec(query).all()
    
        formatted_results = [
            {
                "contract_id": str(contract.contract_id),
                "name": contract.name,
                "long_name": contract.long_name,
                "contract_year": contract.year,
                "customer_id": str(contract.customer_id),
            }
            for contract in results
        ]

        return formatted_results


    def search_contracts_and_balance(self, filters: FilterContract):
        query = select(Contract.contract_id, Contract.short_name, Contract.object_status_id, 
                       balances_contracts.contract_amount, balances_contracts.invoiced_amount, balances_contracts.payment_amount, balances_contracts.settled_amount, 
                       balances_contracts.final_balance_estimated, CatTaxes.cat_tax_id, CatTaxes.short_name.label('cat_tax_name'), CatMonedaSat.cat_moneda_sat_id, CatMonedaSat.short_name.label('cat_moneda_name')).join(
                       balances_contracts, Contract.contract_id == balances_contracts.contract_id).join(
                       CatTaxes, Contract.cat_tax_id == CatTaxes.cat_tax_id).join(
                       CatMonedaSat, Contract.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id).where(
                       Contract.customer_id == filters.customer_id and Contract.company_id == filters.company_id)

        results = self.session_manager.session.exec(query).all()


        formatted_results = [
            {
                "contract_id": str(contract.contract_id),
                "name": contract.short_name,
                "object_status_id": str(contract.object_status_id),
                "contract_amount": str(contract.contract_amount),
                "invoiced_amount": str(contract.invoiced_amount),
                "payment_amount": str(contract.payment_amount),
                "settled_amount": str(contract.settled_amount),
                "final_balance_estimated": str(contract.final_balance_estimated),
                "cat_tax_id": contract.cat_tax_id,
                "cat_tax_short_name": contract.cat_tax_name,
                "cat_moneda_sat_id": contract.cat_moneda_sat_id,
                "cat_moneda_short_name": contract.cat_moneda_name,      
            }
            for contract in results
        ]

        return formatted_results
    


