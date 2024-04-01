from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.cat_usocfdi_sat import CatUsocfdiSat
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.catalogs.cat_regimenfiscal_usocfdi_sat import (
    RegimenfiscalUsocfdiSat,
)

# from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
# from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.strategies.catalogs.cat_regimenfiscal_sat_strategy import (
    CatRegimenfiscalSatStrategy,
)
from domain.utils.query_builder import QueryBuilder
from ..base_repository import BaseRepository


class CatRegimenFiscalSatRepository(BaseRepository):
    def __init__(self, model, session):
        super().__init__(model, session)

    def perform_search(self, search_query):
        builder = QueryBuilder(self.model)
        builder.reset_query()

        strategy = CatRegimenfiscalSatStrategy()
        strategy.apply(builder, self.model)

        if search_query:
            condition = (
                RegimenfiscalUsocfdiSat.name.ilike(f"%{search_query}%")
                | RegimenfiscalUsocfdiSat.long_name.ilike(f"%{search_query}%")
                | RegimenfiscalUsocfdiSat.short_name.ilike(f"%{search_query}%")
                | RegimenfiscalUsocfdiSat.name.ilike(f"%{search_query}%")
                | CatStatus.name.ilike(f"%{search_query}%")
            )
            builder.add_condition(condition)

        builder.add_select_columns(
            RegimenfiscalUsocfdiSat.regimenfiscal_usocfdi_sat_id,
            RegimenfiscalUsocfdiSat.name,
            RegimenfiscalUsocfdiSat.short_name,
            RegimenfiscalUsocfdiSat.long_name,
            CatUsocfdiSat.long_name.label("cat_usocfdi_sat_name"),
            CatRegimenfiscalSat.long_name.label("cat_regimenfiscal_sat_name"),
            CatUsocfdiSat.cat_usocfdi_sat_id,
            CatRegimenfiscalSat.cat_regimenfiscal_sat_id,
            CatUsocfdiSat.cat_usocfdi_sat_id,
            CatRegimenfiscalSat.cat_regimenfiscal_sat_id,
            CatStatus.name.label("object_status_id"),
            RegimenfiscalUsocfdiSat.created_by,
            RegimenfiscalUsocfdiSat.created_at,
            RegimenfiscalUsocfdiSat.updated_by,
            RegimenfiscalUsocfdiSat.updated_at,
        )
        query = builder.build()

        results = self.session.execute(query).mappings().all()
        return results
