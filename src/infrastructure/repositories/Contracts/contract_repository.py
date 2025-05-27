from decimal import Decimal
import logging
from sqlmodel import Session, and_, func, select
from sqlalchemy.exc import SQLAlchemyError
from application.Mappers.xml.InvoiceMapper import InvoiceMapper
from domain.entities.contracts.balances_contracts import BalancesContracts
from domain.entities.contracts.contracts import Contract
from domain.entities.invoice.contract_invoice import ContractInvoice
from domain.entities.invoice.invoices import Invoices
from domain.ports.repositories.contract_repository_port import ContractRepositoryPort
from domain.utils.response_message import ErrorMessage
from domain.utils.status_enums import Facturas

logger = logging.getLogger(__name__)

class ContractRepository(ContractRepositoryPort):
    def __init__(self, session: Session):
        self.session = session

    def insert(self, invoice):
        model = InvoiceMapper.to_model(invoice)
        self.session.add(model)
        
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
                "contract_amount": balance.contract_amount,
                "invoiced_amount": balance.invoiced_amount,
                "overbill_authorization": bool(balance.overbill_authorization),
                "overbill_amount": balance.overbill_amount,
                "contract_name": balance.short_name,
            }
            
