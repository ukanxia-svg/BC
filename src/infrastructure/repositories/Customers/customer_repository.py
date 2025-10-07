from sqlmodel import Session, select
from typing import Optional, Tuple
from domain.entities.customers.customers import CustomerClassification, Customers, SubsidiaryCustomerClassBlockDays, SubsidiaryCustomerCreditDays


class CustomerRepository:
    
    def __init__(self, session: Session):
        self.session = session
    
    def get_credit_days_config_by_customer(
        self, 
        subsidiary_id: str,
        customer_id: str
    ) -> Optional[SubsidiaryCustomerCreditDays]:
        """
        Obtiene la configuración de días de crédito para un cliente específico.
        """
        statement = (
            select(SubsidiaryCustomerCreditDays.credit_days)
            .join(
                Customers,
                Customers.cat_customer_classification_id == SubsidiaryCustomerCreditDays.cat_customer_classification_id
            )
            .where(
                SubsidiaryCustomerCreditDays.subsidiary_id == subsidiary_id,
                Customers.customer_id == customer_id
            )
        )
        return self.session.exec(statement).first()

    def get_block_days_config_by_customer(
            self, 
            subsidiary_id: str,
            customer_id: str
        ) -> Optional[Tuple[int, int]]:
            """
            Obtiene la configuración de días de bloqueo para un cliente.
            Retorna una tupla (block_days, customer_diamond_days) o None si no existe.
            """
            statement = (
                select(
                    SubsidiaryCustomerClassBlockDays.block_days,
                    SubsidiaryCustomerClassBlockDays.customer_diamond_days
                )
                .join(
                    Customers,
                    Customers.cat_customer_classification_id == SubsidiaryCustomerClassBlockDays.cat_customer_classification_id
                )
                .where(
                    SubsidiaryCustomerClassBlockDays.subsidiary_id == subsidiary_id,
                    Customers.customer_id == customer_id
                )
            )
            return self.session.exec(statement).first()
          
          