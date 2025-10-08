from sqlalchemy import MetaData
from sqlmodel import or_, select, update, delete, and_
from datetime import datetime

from domain.entities.payments.payment_record import PaymentRecord
from domain.entities.payments.payment_record_invoice import PaymentRecordInvoice
from domain.entities.invoice.invoices import Invoices
from domain.entities.invoice.invoice_fix_data import InvoiceFixData
from domain.entities.customers.customers import Customers
from domain.entities.companies.company import Company

class PaymentRecordRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
        self.metadata = MetaData()

    def find(self, payment_record_id: str):
        try:
            query = select(PaymentRecord).where(PaymentRecord.payment_record_id == payment_record_id)
            result = self.session_manager.session.execute(query).scalars().first()
            return result
        except Exception as e:
            self.session_manager.session.rollback()
            raise e
        
    def create(self, data: dict):
        try:
            payment_record = PaymentRecord(**data)
            self.session_manager.session.add(payment_record)
            self.session_manager.session.flush()
            return payment_record
        except Exception as e:
            self.session_manager.session.rollback()
            raise e
    
    def update(self, payment_record_id: str, data: dict):
        try:
            query = update(PaymentRecord).where(PaymentRecord.payment_record_id == payment_record_id).values(**data)
            result = self.session_manager.session.execute(query)
            self.session_manager.session.flush()
                
            return result
        except Exception as e:
            self.session_manager.session.rollback()
            raise e


    def delete(self, payment_record_id: str):
        try:
            query = delete(PaymentRecord).where(PaymentRecord.payment_record_id == payment_record_id)
            payment_record = self.session_manager.session.exec(query)
            self.session_manager.session.commit()
            return payment_record
        except Exception as e:
            self.session_manager.session.rollback()
            raise e

    def list_payment_records_without_proof_retention_older_than(self, cutoff_datetime: datetime):
        try:
            query = (
                select(
                    PaymentRecord.payment_record_id,
                    PaymentRecord.customer_id,
                    PaymentRecord.bank_account,
                    PaymentRecord.reference_bankfeed,
                    PaymentRecord.total_amount,
                    PaymentRecord.created_at,
                    Customers.name.label('customer_name'),
                    Customers.short_name.label('customer_short_name'),
                    Company.name.label('company_name')
                )
                .join(Customers, PaymentRecord.customer_id == Customers.customer_id)
                .join(Company, PaymentRecord.company_id == Company.company_id)
                .where(
                    and_(
                        or_(
                            PaymentRecord.proof_retention == False,
                            PaymentRecord.proof_retention.is_(None)
                        ),
                        PaymentRecord.created_at < cutoff_datetime
                    )
                )
            )
        
            results = self.session_manager.session.exec(query).all()
            
            payment_records = [
                {
                    'payment_record_id': str(row.payment_record_id),
                    'customer_id': str(row.customer_id),
                    'bank_account': row.bank_account,
                    'reference_bankfeed': row.reference_bankfeed,
                    'total_amount': str(row.total_amount),
                    'created_at': row.created_at.isoformat() if row.created_at else None,
                    'customer_name': row.customer_name,
                    'customer_short_name': row.customer_short_name,
                    'company_name': row.company_name,
                }
                for row in results
            ]

            return payment_records

        except Exception as e:
            self.session_manager.session.rollback()
            raise e

    def fetch_invoices_for_payment_records(self, payment_record_ids: list) -> dict:
        """Fetch all invoices related to the given payment record IDs."""
        try:
            query = (
                select(
                    PaymentRecordInvoice.payment_record_id,
                    PaymentRecordInvoice.invoice_id,
                    PaymentRecordInvoice.amount_total,
                    InvoiceFixData.formatted_folio
                )
                .join(Invoices, PaymentRecordInvoice.invoice_id == Invoices.invoice_id)
                .join(InvoiceFixData, Invoices.invoice_id == InvoiceFixData.invoice_id)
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
