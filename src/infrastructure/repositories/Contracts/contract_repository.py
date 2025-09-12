from decimal import ROUND_HALF_UP, Decimal
import logging
import pendulum
from sqlmodel import Session, and_, func, select
from sqlalchemy.exc import SQLAlchemyError
from application.Mappers.xml.InvoiceMapper import InvoiceMapper
from domain.aggregates.InvoiceAggregate import InvoiceAggregate
from domain.entities.contracts.balances_contracts import BalancesContracts
from domain.entities.contracts.contracts import Contract
from domain.entities.credit.credit import CreditNote, CreditNoteInvoice
from domain.entities.invoice.contract_invoice import ContractInvoice
from domain.entities.invoice.invoices import Invoices
from domain.repositories.GeneralRepository.GeneralRepository import GeneralRepository
from domain.utils.constants import TZ
from domain.utils.response_message import ErrorMessage
from domain.utils.status_enums import Facturas, NotasDeCredito

logger = logging.getLogger(__name__)

class ContractRepository(GeneralRepository):
    def __init__(self, session: Session):
        super().__init__(session)
        self.session = session
        
    def get_releasable_subtotal_contract_by_id(self, invoice_ids, contract_id):
        try:
            query = (
                select(
                    func.sum(ContractInvoice.subtotal_amount)
                )
                .select_from(Invoices)
                .join(ContractInvoice, Invoices.invoice_id == ContractInvoice.invoice_id, isouter=True)
                .where(
                    and_(
                        ContractInvoice.invoice_id.in_(invoice_ids), 
                        ContractInvoice.contract_id == contract_id,
                        Invoices.object_status_id.notin_([Facturas.CANCELADO.value])
                    )
                )
            )
            result = self.session.exec(query).first()
            if result is None:
                return Decimal(0)
        
            return Decimal(result)
        except SQLAlchemyError as e:
            logger.error(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")
            return 0

    def get_contract_invoiced_amount(self, contract_id):
        query = select(
            BalancesContracts.contract_amount,
            BalancesContracts.invoiced_amount,
            Contract.overbill_authorization,
            Contract.overbill_amount,
            Contract.short_name
        ).join(
            Contract, Contract.contract_id == BalancesContracts.contract_id
        ).where(
            Contract.contract_id == contract_id
        )

        balance = self.session.exec(query).first()
        return {
                "contract_amount": balance.contract_amount or 0,
                "invoiced_amount": balance.invoiced_amount or 0,
                "overbill_authorization": bool(balance.overbill_authorization),
                "overbill_amount": balance.overbill_amount or 0,
                "contract_name": balance.short_name,
            }
            
    def update_paid_billing_amount_contract(self, data: dict):
        query = select(BalancesContracts).where(BalancesContracts.contract_id == data.get("contract_id"))  
        contract_balance_row =  self.session.exec(query).one_or_none()

        if contract_balance_row:
            contract_balance_row.invoiced_amount = data.get("new_amount", 0)
            contract_balance_row.updated_by = data.get("created_by")
            contract_balance_row.updated_at = pendulum.now(tz=TZ)
            self.session.add(contract_balance_row)

    def billed_amount_contract(self, contract_id):
            amount_invoice_query =  (select(
                func.coalesce((func.sum(ContractInvoice.subtotal_amount)), 0)
            )
            .join(Invoices, and_(Invoices.invoice_id == ContractInvoice.invoice_id, Invoices.object_status_id.notin_([Facturas.CANCELADO.value, Facturas.CANCELADA_POR_SUSTITUCION.value])))
            .where(ContractInvoice.contract_id == contract_id)
            )

            amount_invoice = self.session.exec(amount_invoice_query).first()

            amount_credit_note_query = (
                select(
                    func.coalesce((func.sum(CreditNoteInvoice.total_related)), 0)
                )
                .join(Invoices, and_(Invoices.invoice_id == CreditNoteInvoice.invoice_id, Invoices.object_status_id.notin_([Facturas.CANCELADO.value, Facturas.CANCELADA_POR_SUSTITUCION.value])))
                .join(CreditNote, and_(CreditNote.credit_note_id ==  CreditNoteInvoice.credit_note_id, CreditNote.object_status_id.notin_([NotasDeCredito.CANCELADO.value])))
                .join(ContractInvoice, ContractInvoice.invoice_id == Invoices.invoice_id)
                .where(ContractInvoice.contract_id == contract_id)
            )

            amount_credit_note = self.session.exec(amount_credit_note_query).first()

            billing_amount_contract = amount_invoice - amount_credit_note

            return Decimal(billing_amount_contract).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

