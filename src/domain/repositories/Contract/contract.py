from sqlmodel import select
from domain.entities.contracts.contracts import Contract
from domain.entities.filter import FilterContract


class ContractRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
    

    def search_contract(self, filters: FilterContract):
        query = select(Contract)
     
        # print('-----------------------------------------------')
        # print(query)
        # print('-----------------------------------------------')
        results = self.session_manager.session.exec(query).all()
        print('*****************************************************')
        print(results)
        print('*****************************************************')

        return results
    


