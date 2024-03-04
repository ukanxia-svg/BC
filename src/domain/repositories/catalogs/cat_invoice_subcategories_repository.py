from sqlalchemy import select, Table, MetaData
from ..base_repository import BaseRepository
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes


class CatInvoiceSubTypesRepository(BaseRepository):
    def __init__(self, model, session):
        super().__init__(model, session)
        self.metadata = MetaData()

    def get_subtypes_with_type_name(self):
        cat_invoice_subtypes_table = CatInvoiceSubTypes.__table__
        cat_invoice_types_table = Table(
            "cat_invoice_types",
            self.metadata,
            autoload_with=self.session.bind,
            schema="billing-collect",
        )
        object_status_table = Table(
            "object_status",
            self.metadata,
            autoload_with=self.session.bind,
            schema="billing-collect",
        )
        cat_status_table = Table(
            "cat_status",
            self.metadata,
            autoload_with=self.session.bind,
            schema="billing-collect",
        )

        stmt = select(
            cat_invoice_subtypes_table.c.cat_invoice_subcategory_id,
            cat_invoice_subtypes_table.c.name,
            cat_invoice_subtypes_table.c.long_name,
            cat_status_table.c.name.label("object_status_id"),
            cat_invoice_subtypes_table.c.created_by,
            cat_invoice_subtypes_table.c.created_at,
            cat_invoice_subtypes_table.c.updated_by,
            cat_invoice_subtypes_table.c.updated_at,
            cat_invoice_types_table.c.name.label("cat_invoice_type_id"),
        ).select_from(
            cat_invoice_subtypes_table.join(
                cat_invoice_types_table,
                cat_invoice_subtypes_table.c.cat_invoice_type_id
                == cat_invoice_types_table.c.cat_invoice_type_id,
            )
            .join(
                object_status_table,
                cat_invoice_subtypes_table.c.object_status_id
                == object_status_table.c.object_status_id,
            )
            .join(
                cat_status_table,
                object_status_table.c.cat_status_id == cat_status_table.c.cat_status_id,
            )
        )
        results = self.session.execute(stmt).fetchall()
        return results
