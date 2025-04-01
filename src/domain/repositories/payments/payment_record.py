from sqlalchemy import MetaData
from sqlmodel import update

from domain.entities.payments.payment_record import PaymentRecord

class PaymentRecordRepository:
    def __init__(self, session) -> None:
        self.session = session
        self.metadata = MetaData()
        
    def create(self, data: dict):
        try:
            payment_record = PaymentRecord(**data)
            self.session.add(payment_record)
            self.session.flush()
            return payment_record
        except Exception as e:
            self.session.rollback()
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
