from domain.entities.contracts.contracts import Contract
from domain.strategies.query_strategy import QueryStrategy


class ContractStrategy(QueryStrategy):
    def apply(self, query_builder, model=None, outer=True):
        if model is None:
            raise ValueError("Model must be provided for the strategy to apply.")
        query_builder.add_join(
            Contract,
            model.contract_id == Contract.contract_id,
            is_outer=outer,
        )
        return query_builder
