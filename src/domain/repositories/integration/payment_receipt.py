import logging
from pendulum import now
from sqlmodel import select
from uuid_extensions import uuid7
from sqlalchemy import MetaData, update

from domain.utils.constants import TZ
from domain.entities.models import PaymentInvoice
from domain.entities.payments.payments import Payment
from domain.entities.filter import FilterPaymentReceipt
from domain.repositories.base_repository import BaseRepository
from domain.entities.integration.payment_receipt import PaymentReceipt
from domain.entities.payments.payment_supplement import PaymentSupplement

logger = logging.getLogger(__name__)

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
    

    def create_payment_receipt_by_complement(self, payment_suplement_id):
        try:
            query = select(PaymentSupplement.payment_id, PaymentInvoice.payment_invoice_id, PaymentInvoice.invoice_id)\
            .join(Payment, Payment.payment_id == PaymentSupplement.payment_id)\
            .join(PaymentInvoice, PaymentInvoice.payment_id == PaymentSupplement.payment_id)\
            .where(
                PaymentSupplement.payment_supplement_id == payment_suplement_id
            )
            for item in self.session_manager.session.exec(query).all():
                data = item._asdict()
                data["rel_id"] = data.pop("payment_invoice_id")
                data["is_available"] = "false"
                data["integration_payment_receipt_id"] = str(uuid7())
                receipt = PaymentReceipt(**data)
                self.session_manager.session.add(receipt)
        except Exception as error:
            logger.debug(f"Payment Receipt {payment_suplement_id} Error en la actualizacion payment receipt: {error}")
    
    def create_payment_receipt_by_payment(self, payment_id):
        try:
            query = select(PaymentInvoice.payment_invoice_id,PaymentInvoice.invoice_id, PaymentInvoice.payment_id)\
                .where(PaymentInvoice.payment_id == payment_id)
            data = self.session_manager.session.exec(query).all()
            print(len(data))
            for item in data:
                print(item)
                data = item._asdict()
                data["rel_id"] = data.pop("payment_invoice_id")
                data["is_available"] = "false"
                data["integration_payment_receipt_id"] = str(uuid7())
                receipt = PaymentReceipt(**data)
                self.session_manager.session.add(receipt)
                self.session_manager.session.flush()
        except Exception as error:
            logger.debug(f"Payment Receipt {payment_id} Error en la actualizacion payment receipt: {error}")
        
    
    def update_payment_receipt(self, payment_supplement_id, status="true"):

        try:
            query = select(PaymentSupplement.payment_id)\
            .where(PaymentSupplement.payment_supplement_id == payment_supplement_id)
            pagos = self.session_manager.session.exec(query).all()
            if not pagos:
                return
            for document in pagos:
                query = select(PaymentReceipt).where(PaymentReceipt.payment_id == document)
                payment_recipt = self.session_manager.session.exec(query).one_or_none()
                payment_recipt.is_available = status
                payment_recipt.updated_at = now(tz=TZ)
        except Exception as error:
            logger.debug(f"Payment Receipt {payment_supplement_id} Error en la Cancelacion payment receipt: {error}")