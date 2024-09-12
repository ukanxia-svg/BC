from domain.entities.filter import FilterPaymentReceipt
from sqlmodel import select, func
from domain.entities.integration.payment_receipt import PaymentReceipt
from domain.repositories.base_repository import BaseRepository
from sqlalchemy import Table, MetaData, Exists, update


class PaymentReceiptRepository(BaseRepository):

    def __init__(self, model, session) -> None:
        super().__init__(model, session)
        self.metadata = MetaData()
        self.session_manager = session


    def insert(self, data_entity):
        self.session_manager.session.add(data_entity)

    def get_payment_receipt(self, filter: FilterPaymentReceipt):

        query = (
            select(
                PaymentReceipt.invoice_id,
                PaymentReceipt.payment_id,
                PaymentReceipt.rel_id,
                PaymentReceipt.integration_payment_receipt_id
            )
            .where(PaymentReceipt.invoice_id == filter.invoice_id)
            .where(PaymentReceipt.payment_id == filter.payment_id)
            .where(PaymentReceipt.rel_id == filter.rel_id)
        )

        return self.session_manager.session.exec(query).mappings().all()

    def update_payment_receipt_apply(self, filter: FilterPaymentReceipt):
        query = update(PaymentReceipt).where(
            PaymentReceipt.integration_payment_receipt_id == filter.integration_payment_receipt_id
        ).values({
            PaymentReceipt.is_available : filter.is_available
        })
        self.session_manager.session.execute(query)