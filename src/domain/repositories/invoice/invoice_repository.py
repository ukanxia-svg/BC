from sqlalchemy import select, Table, MetaData, func
from ..base_repository import BaseRepository
from domain.entities.invoice.invoices import Invoices
from domain.entities.invoice.invoice_details import InvoiceDetails



class InvoiceRepository(BaseRepository):

    def __init__(self, model, session) -> None:
        super().__init__(model, session)
        self.metadata = MetaData()
        self.session_manager = session

    def insert(self, data_entity):
        self.session_manager.session.add(data_entity)
    
    def get_invoices_base_all(self):
        invoices = Invoices.__table__
        invoice_fixed_data = Table(
            "invoice_fixed_data",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema="billing-collect"
        )
        
        general_public = Table(
            "general_public",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema="billing-collect"
        )

        stmt = select(
            invoices.c.invoice_id,
            invoices.c.folio,
            invoices.c.customer_id,
            invoices.c.date_invoice,
            invoices.c.subtotal,
            invoices.c.total,
            invoices.c.iva_amount,
            invoices.c.observations,
            invoices.c.cost_center, 
            invoice_fixed_data.c.rfc.label('rfc'),
            invoice_fixed_data.c.name.label('name'),
            invoice_fixed_data.c.short_name.label('short_name'),
            general_public.c.year.label('year')
        ).select_from(
            invoices
            .join(invoice_fixed_data, invoices.c.invoice_id == invoice_fixed_data.c.invoice_id)
            .outerjoin(general_public, invoices.c.invoice_id == general_public.c.invoice_id)
        )

        results = self.session.session.execute(stmt).fetchall()
        return results