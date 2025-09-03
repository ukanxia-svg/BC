from venv import logger
from sqlmodel import select, and_
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.cat_type_tax import CatTypeTax

from domain.entities.catalogs.subsidiary_taxes import SubsidiaryTaxes
from domain.strategies.catalogs.cat_type_taxes_strategy import CatTypeTaxeStrategy
from domain.utils.query_builder import QueryBuilder
from domain.utils.response_message import ErrorMessage
from domain.utils.status_enums import Generico, Taxes
from ..base_repository import BaseRepository


class CatTaxesRepository(BaseRepository):
    def __init__(self, model, session):
        super().__init__(model, session)

    def perform_search(self, search_query):
        builder = QueryBuilder(self.model)
        builder.reset_query()

        strategy = CatTypeTaxeStrategy()
        strategy.apply(builder, self.model)

        if search_query:
            condition = (
                CatTaxes.name.ilike(f"%{search_query}%")
                | CatTaxes.long_name.ilike(f"%{search_query}%")
                | CatTaxes.short_name.ilike(f"%{search_query}%")
                | CatTaxes.name.ilike(f"%{search_query}%")
                | CatStatus.name.ilike(f"%{search_query}%")
            )
            builder.add_condition(condition)

        builder.add_select_columns(
            CatTaxes.cat_tax_id,
            CatTaxes.name,
            CatTaxes.long_name,
            CatTaxes.tax_percentage,
            CatTaxes.tax_number,
            CatTaxes.cat_type_tax_id,
            CatTypeTax.long_name.label("cat_type_tax_name"),
            CatStatus.name.label("object_status_id"),
            CatTaxes.created_by,
            CatTaxes.created_at,
            CatTaxes.updated_by,
            CatTaxes.updated_at,
        )
        query = builder.build()

        results = self.session.execute(query).mappings().all()
        return results

    def get_tax_by_subsidiary(self, filter):

        object_status_id = (
            filter.object_status_id
            if filter.object_status_id
            else Generico.ACTIVO.value
        )
        query = (
            select(
                CatTaxes.cat_tax_id,
                CatTaxes.cat_type_tax_id,
                CatTaxes.tax_number,
                CatTaxes.tax_percentage,
                CatTaxes.name,
                CatTaxes.short_name,
                CatTaxes.long_name,
                CatTaxes.object_status_id,
                CatTaxes.objeto_impuesto,
            )
            .join(SubsidiaryTaxes, CatTaxes.cat_tax_id == SubsidiaryTaxes.cat_tax_id)
            .where(
                and_(
                    SubsidiaryTaxes.subsidiary_id == filter.subsidiary_id,
                    SubsidiaryTaxes.object_status_id == object_status_id,
                )
            )
        )

        if filter.cat_type_tax_id:
            query = query.where(
                CatTaxes.cat_type_tax_id.in_([filter.cat_type_tax_id, Taxes.SIN_IVA.value])
            )

        if filter.tax_number or filter.tax_number == 0:
            if str(filter.tax_number).upper() in {"EXENTO", "99", "99.0"}:
                query = query.where(CatTaxes.short_name == 'EXENTO')
            else:
                query = query.where(CatTaxes.tax_number == filter.tax_number)

        return self.session.session.execute(query).all()
    
    def get_tax_number(self, cat_tax_id):
        try:
            query = select(CatTaxes).where(CatTaxes.cat_tax_id == cat_tax_id)
            tax_number = self.session.session.exec(query).first()
            return tax_number
        except Exception as e:
            logger.error(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")
            return None
        
    def get_cat_tax_id_by_tax_percentage(self, tax_percentage):
        try:
            query = select(CatTaxes.cat_tax_id).where(CatTaxes.tax_percentage == tax_percentage)
            cat_tax_id = self.session.session.exec(query).first()
            return cat_tax_id
        except Exception as e:
            logger.error(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")
            return None
        
    def get_cat_taxes(self, tax_id: str):
        stmt = select(self.model).where(self.model.cat_tax_id == tax_id)
        return self.session.exec(stmt).one_or_none()