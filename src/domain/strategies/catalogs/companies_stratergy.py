from domain.entities.companies.company import Company
from domain.strategies.query_strategy import QueryStrategy

class CompanyStratergy(QueryStrategy):
    def __init__(self, company_id):
        self.company_id = company_id
    def apply(self, query_builder, model=None):
        if model is None:
            raise ValueError("Model must be provided for the strategy to apply.")
        query_builder.add_join(
            Company,
            model.company_id == Company.company_id,
            is_outer=True,
        )
        query_builder.add_condition(Company.company_id == self.company_id)
        return query_builder
