from sqlalchemy import MetaData
from sqlmodel import select, update

from domain.entities.payments.payment_record_invoice import PaymentRecordInvoice
from domain.entities.invoice.invoices import Invoices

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

    def list_by_payment_record_ids(self, payment_record_ids: list[str]):
        try:
            # TODO!: add formatted_folio to payment_record_invoices  # noqa: S1135
            query = (
                select(
                    PaymentRecordInvoice.payment_record_id,
                    PaymentRecordInvoice.invoice_id,
                    PaymentRecordInvoice.amount_total,
                    Invoices.invoice_fixed_data.get('formatted_folio').label('formatted_folio')
                )
                .join(Invoices, PaymentRecordInvoice.invoice_id == Invoices.invoice_id)
                .where(PaymentRecordInvoice.payment_record_id.in_(payment_record_ids))
            )
            
            results = self.session_manager.session.exec(query).all()

            invoices_by_payment_record = {}
    
            for row in results:
                payment_record_id = str(row.payment_record_id)
                if payment_record_id not in invoices_by_payment_record:
                    invoices_by_payment_record[payment_record_id] = []
                
                invoices_by_payment_record[payment_record_id].append({
                    'invoice_id': str(row.invoice_id),
                    'amount_total': float(row.amount_total) if row.amount_total else 0.0,
                    'formatted_folio': row.formatted_folio
                })
            
            return invoices_by_payment_record

        except Exception as e:
            self.session_manager.session.rollback()
            raise e
