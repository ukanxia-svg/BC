from sqlalchemy import MetaData
from sqlmodel import update

from domain.entities.payments.payment_record_invoice import PaymentRecordInvoice

class PaymentRecordInvoiceRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
        self.metadata = MetaData()
        
    def create(self, data: dict):
        try:
            payment_record_invoice = PaymentRecordInvoice(**data)
            self.session_manager.session.add(payment_record_invoice)
            self.session_manager.session.flush()
            return payment_record_invoice
        except Exception as e:
            self.session_manager.session.rollback()
            raise e
    
    def update(self, payment_record_invoice_id: str, data: dict):
        try:
            query = (
                update(PaymentRecordInvoice)
                .where(PaymentRecordInvoice.payment_record_invoice_id == payment_record_invoice_id)
                .values(**data)
            )
            result = self.session_manager.session.execute(query)
            self.session_manager.session.flush()
                
            return result
        except Exception as e:
            self.session_manager.session.rollback()
            raise e
