from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.credit.credit import CreditNoteFixedData
from domain.strategies.query_strategy import QueryStrategy


class CatRegimenfiscalSatCreditNotesStrategy(QueryStrategy):
    def apply(self, query_builder, model=None):
        if model is None:
            raise ValueError("Model must be provided for the strategy to apply.")

        query_builder.add_join(
            CreditNoteFixedData,
            model.credit_note_id == CreditNoteFixedData.credit_note_id,
            is_outer=True,
        )
        query_builder.add_join(
            CatRegimenfiscalSat,
            CreditNoteFixedData.cat_regimenfiscal_sat_id
            == CatRegimenfiscalSat.cat_regimenfiscal_sat_id,
            is_outer=True,
        )
        return query_builder
