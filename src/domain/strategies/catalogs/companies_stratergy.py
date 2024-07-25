from domain.entities.companies.company import Company
from domain.strategies.query_strategy import QueryStrategy


class CompanyStratergy(QueryStrategy):
    def apply(self, query_builder, model=None):
        if model is None:
            raise ValueError("Model must be provided for the strategy to apply.")
        query_builder.add_join(
            Company,
            model.company_id == Company.company_id,
            is_outer=True,
        )
        return query_builder
