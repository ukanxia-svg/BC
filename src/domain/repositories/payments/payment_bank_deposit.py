
from sqlmodel import select

from domain.entities.customers.customers import Customers
from domain.entities.payments.bank_deposit import BankDeposit
from domain.entities.payments.payments import Payment


class PaymentBankDepositRepository:
    def __init__(self, session):
        self.session = session

    def payment_bankdeposit_has_customer(self, payment_id, bank_deposit_id):
        """
        Valida si el payment o el bank deposit ya están asociados a un cliente.
        Si lo están, regresa un mensaje con la Referencia SAP y el cliente (short_name - name).
        Si no, regresa None.
        """

        payment_row = self.session.exec(
            select(
                Payment.reference_bankfeed,
                Customers.short_name,
                Customers.name 
            )
            .join(Customers, Customers.customer_id == Payment.customer_id)
            .where(Payment.payment_id == payment_id)
            .limit(1)
        ).first()

        if payment_row:
            pay_ref, cust_short, cust_name = payment_row
            return (
                f"El pago con Referencia SAP {pay_ref} ya está asociado "
                f"al cliente {cust_short} - {cust_name}"
            )

        bankdeposit_row = self.session.exec(
            select(
                BankDeposit.reference_bankfeed,  
                Customers.short_name,  
                Customers.name   
            )
            .join(Customers, Customers.customer_id == BankDeposit.customer_id)
            .where(BankDeposit.bank_deposit_id == bank_deposit_id)
            .limit(1)
        ).first()

        if bankdeposit_row:
            dep_ref, cust_short, cust_name = bankdeposit_row
            return (
                f"El depósito bancario con Referencia SAP {dep_ref} ya está asociado "
                f"al cliente {cust_short} - {cust_name}"
            )

        return None