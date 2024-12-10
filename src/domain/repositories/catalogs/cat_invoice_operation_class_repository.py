from sqlalchemy import MetaData, select
from sqlalchemy.orm import aliased
from sqlmodel import select, and_
from ..base_repository import BaseRepository
from domain.entities.catalogs.cat_invoice_operation_class import (
    CatInvoiceOperationClass,
)
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.utils.status_enums import Generico

class CatInvoiceOperationClassRepository(BaseRepository):
    def __init__(self, model, session):
        super().__init__(model, session)
        self.metadata = MetaData()

    def search_invoice_operation_class_with_status(self, search_query):
        cio = aliased(CatInvoiceOperationClass)
        stat = aliased(CatStatus)
        obj_stat = aliased(ObjectStatus)
        cis = aliased(CatInvoiceSubTypes)

        stmt = (
            select(
                cio.cat_invoice_operation_class_id,
                cio.name,
                cio.short_name,
                cio.long_name,
                cis.long_name.label("cat_invoice_subcategory_id"),
                cis.cat_invoice_subcategory_id,
                cio.created_by,
                cio.created_at,
                cio.updated_by,
                cio.updated_at,
                stat.name.label("object_status_id"),
            )
            .join(obj_stat, cio.object_status_id == obj_stat.object_status_id)
            .join(stat, obj_stat.cat_status_id == stat.cat_status_id)
            .join(cis, cio.cat_invoice_subcategory_id == cis.cat_invoice_subcategory_id)
            .select_from(cio)
        )

        if search_query:
            search_conditions = (
                cio.short_name.ilike(f"%{search_query}%")
                | cio.long_name.ilike(f"%{search_query}%")
                | stat.name.ilike(f"%{search_query}%")
            )
            stmt = stmt.where(search_conditions)

        results = self.session.execute(stmt).fetchall()
        return results
    
    def get_invoice_opration_class_by_filters(self, filter):

        object_status_id = (
            filter.object_status_id
            if filter.object_status_id
            else Generico.ACTIVO.value
        )

        query = (
            select(
                CatInvoiceOperationClass.cat_invoice_operation_class_id,
                CatInvoiceOperationClass.name,
                CatInvoiceOperationClass.short_name,
                CatInvoiceOperationClass.long_name,
                CatInvoiceOperationClass.cat_invoice_subcategory_id,
                CatInvoiceOperationClass.object_status_id,
            )
            .where( CatInvoiceOperationClass.object_status_id == object_status_id, )
        )

        if filter.short_name:
            query = query.where(CatInvoiceOperationClass.short_name == filter.short_name)
        
        if filter.cat_invoice_subcategory_id:
            query = query.where(CatInvoiceOperationClass.cat_invoice_subcategory_id == filter.cat_invoice_subcategory_id)

        return self.session.session.execute(query).first()
    
