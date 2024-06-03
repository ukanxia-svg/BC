from typing import Optional
from sqlmodel import select
from domain.entities.contracts.contracts import Contract
from domain.entities.filter import FilterContract


class ContractRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
    

    def search_contract(self, filters: FilterContract):
        query = select(Contract).where(Contract.contract_id == filters.contract_id and Contract.customer_id == filters.customer_id and Contract.year == filters.contract_year)
     
        results = self.session_manager.session.exec(query).all()
        formatted_relations = [
            {
                "contract_id": row.contract_id,
                "contract_year": row.year,
                "customer_id": row.customer_id,
            }
            for row in results
        ] 
        return formatted_relations if results else None
    


