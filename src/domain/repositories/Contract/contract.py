from typing import Optional
from sqlmodel import select, and_
from domain.entities.contracts.contracts import Contract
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
    


