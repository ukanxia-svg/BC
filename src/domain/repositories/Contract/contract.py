from decimal import Decimal
import logging
import pendulum
from sqlalchemy import update
from sqlmodel import and_, or_, select, func
from sqlalchemy.exc import SQLAlchemyError
from domain.entities.contracts.contracts import Contract
from domain.entities.contracts.balances_contracts import BalancesContracts
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat

from domain.entities.credit.credit import CreditNote, CreditNoteInvoice
from domain.entities.filter import FilterContract
from domain.entities.filter import FilterContractsByContractId
from domain.entities.invoice.contract_invoice import ContractInvoice
from domain.entities.invoice.invoices import Invoices
from domain.entities.models import PaymentInvoice
from domain.utils.response_message import ErrorMessage
from domain.utils.status_enums import Facturas, NotasDeCredito
from infrastructure.session_manager import SessionManager
from domain.utils.constants import TZ, Subsidiaries
from domain.utils.status_enums import StatusContracts

logger = logging.getLogger(__name__)

class ContractRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def search_contract_id(self, field_name, value):
        field = getattr(Contract, field_name)
        query = select(Contract.contract_id).where(field == value)
        results = self.session_manager.session.exec(query).all()
        if results:
            return str(results[0])
        else:
            return None

    def search_contract(self, filters: FilterContract):
        query = select(Contract)

        if filters.customer_integration_id:
            query = query.where(Contract.customer_integration_id == filters.customer_integration_id)
        elif filters.customer_id:
            query = query.where(
                and_(Contract.customer_id == filters.customer_id,
                     Contract.customer_integration_id.is_(None)))

        if filters.contract_year:
            query = query.where(Contract.year == filters.contract_year)

        results = self.session_manager.session.exec(query).all()

        formatted_results = [
            {
                "contract_id": str(contract.contract_id),
                "name": contract.short_name,
                "long_name": contract.long_name,
                "contract_year": contract.year,
                "customer_id": str(contract.customer_id),
            }
            for contract in results
        ]

        return formatted_results

    def search_contracts_and_balance(self, filters: FilterContract):

        query = (
            select(
                Contract.contract_id,
                Contract.short_name,
                Contract.object_status_id,
                Contract.overbill_authorization,
                Contract.overbill_amount,
                Contract.cat_invoice_type_id,
                BalancesContracts.contract_amount,
                BalancesContracts.invoiced_amount,
                BalancesContracts.payment_amount,
                BalancesContracts.settled_amount,
                BalancesContracts.final_balance_estimated,
                CatTaxes.cat_tax_id,
                CatTaxes.short_name.label('cat_tax_name'),
                CatTaxes.tax_number,
                CatMonedaSat.cat_moneda_sat_id,
                CatMonedaSat.short_name.label('cat_moneda_name')
            )
            .join(BalancesContracts, Contract.contract_id == BalancesContracts.contract_id, isouter=True)
            .join(CatTaxes, Contract.cat_tax_id == CatTaxes.cat_tax_id, isouter=True)
            .join(CatMonedaSat, Contract.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id)
            .where(
                or_(
                    and_(Contract.customer_id == filters.customer_id, Contract.customer_integration_id.is_(None)),
                    Contract.customer_integration_id == filters.customer_id
                )
            )
            .where(Contract.company_id == filters.company_id)
            .where(Contract.subsidiary_id == filters.subsidiary_id)
        )

        results = self.session_manager.session.exec(query).all()

        formatted_results = [
            {
                "contract_id": str(contract.contract_id),
                "name": contract.short_name,
                "object_status_id": str(contract.object_status_id),
                "contract_amount": str(contract.contract_amount),
                "invoiced_amount": str(contract.invoiced_amount),
                "payment_amount": str(contract.payment_amount),
                "settled_amount": str(contract.settled_amount),
                "final_balance_estimated": str(contract.final_balance_estimated),
                "cat_tax_id": contract.cat_tax_id,
                "cat_tax_short_name": contract.cat_tax_name,
                "cat_moneda_sat_id": contract.cat_moneda_sat_id,
                "cat_moneda_short_name": contract.cat_moneda_name,
                "overbill_authorization": bool(contract.overbill_authorization),
                "overbill_amount": contract.overbill_amount,
                "tax_number": contract.tax_number,
                "cat_invoice_type_id": contract.cat_invoice_type_id,
                "amount_available_to_be_billed": (
                (contract.contract_amount or 0) +
                (contract.overbill_amount or 0) -
                (contract.invoiced_amount or 0)),
            }
            for contract in results
        ]

        return formatted_results

    def search_contracts_to_bill_by_contract_id(self, filters: FilterContract):

        query = (
            select(
                Contract.contract_id,
                Contract.short_name,
                CatTaxes.cat_tax_id,
                CatTaxes.short_name.label('cat_tax_name'),
                CatMonedaSat.cat_moneda_sat_id,
                CatMonedaSat.short_name.label('cat_moneda_name')
            )
            .join(BalancesContracts, Contract.contract_id == BalancesContracts.contract_id, isouter=True)
            .join(CatTaxes, Contract.cat_tax_id == CatTaxes.cat_tax_id, isouter=True)
            .join(CatMonedaSat, Contract.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id)
            .where(Contract.contract_id == filters.contract_id)
        )

        results = self.session_manager.session.exec(query).all()

        formatted_results = [
            {
                "contract_id": str(contract.contract_id),
                "name": contract.short_name,
                "cat_tax_id": contract.cat_tax_id,
                "cat_tax_short_name": contract.cat_tax_name,
                "cat_moneda_sat_id": contract.cat_moneda_sat_id,
                "cat_moneda_short_name": contract.cat_moneda_name
            }
            for contract in results
        ]

        return formatted_results

    def get_contract_invoiced_amount(self, value):
        query = select(
            BalancesContracts.contract_amount,
            BalancesContracts.invoiced_amount,
            Contract.overbill_authorization,
            Contract.overbill_amount,
            Contract.short_name
        ).join(
            Contract, Contract.contract_id == BalancesContracts.contract_id
        ).where(
            Contract.contract_id == value
        )

        results = self.session_manager.session.exec(query).all()
        formatted_results = [
            {
                "contract_amount": balance.contract_amount or 0,
                "invoiced_amount": balance.invoiced_amount or 0,
                "overbill_authorization": bool(balance.overbill_authorization),
                "overbill_amount": balance.overbill_amount or 0,
                "contract_name": balance.short_name,
            }
            for balance in results
        ]
        return formatted_results

    def get_releasable_subtotal_contract_by_id(self, invoice_ids, contract_id):
        """
        Calcula la suma de subtotal_amount para un invoice_id y contract_id específico.

        Args:
        invoice_id: El ID del invoice.
        contract_id: El ID del contrato.

        Returns:
        La suma de subtotal_amount o 0 si no se encuentran registros u ocurre un error.
        """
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
            result = self.session_manager.session.exec(query).first()
            if result is None:
                return 0
        
            return result
        except SQLAlchemyError as e:
            logger.error(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")
            return 0


    def update_invoiced_amount_balance_contract(self, contract_id, amount_to_bill):
        query = update(BalancesContracts).where(BalancesContracts.contract_id == contract_id).values(
            invoiced_amount=BalancesContracts.invoiced_amount + amount_to_bill)
        self.session_manager.session.execute(query)

    def contract_invoice_add(self, entity: ContractInvoice):
        self.session_manager.session.add(entity)

    def create_contract(self, data: Contract):
        self.session_manager.session.add(data)
        self.session_manager.session.flush()

    def update_contract(self, data: Contract):
        query = select(Contract).where(Contract.contract_id == data.contract_id)
        exists_contract = self.session_manager.session.exec(query).all()
        if exists_contract:
            query = update(Contract).where(Contract.contract_id == data.contract_id).values(
                name=data.name,
                short_name=data.short_name,
                long_name=data.long_name,
                object_status_id=data.object_status_id,
                customer_id=data.customer_id,
                company_id=data.company_id,
                product_id=data.product_id,
                subsidiary_id=data.subsidiary_id,
                cat_payment_method_id=data.cat_payment_method_id,
                cat_contract_type_id=data.cat_contract_type_id,
                cat_invoice_type_id=data.cat_invoice_type_id,
                cat_tax_id=data.cat_tax_id,
                cat_investment_contract_type_id=data.cat_investment_contract_type_id,
                cat_moneda_sat_id=data.cat_moneda_sat_id,
                begin_date=data.begin_date,
                end_date=data.end_date,
                year=data.year,
                amount=data.amount,
                comments=data.comments,
                overbill_authorization=data.overbill_authorization,
                overbill_amount=data.overbill_amount,
                updated_at=data.updated_at,
                updated_by=data.updated_by
            )
            self.session_manager.session.execute(query)
            self.session_manager.session.flush()
        else:
            raise Exception("Contract not found")

    def add_contract_balance(self, data: BalancesContracts):
        query = select(BalancesContracts).where(BalancesContracts.contract_id == data.contract_id)
        exists_balance = self.session_manager.session.exec(query).all()
        if exists_balance:
            query = update(BalancesContracts).where(BalancesContracts.contract_id == data.contract_id).values(
                contract_amount=data.contract_amount,
                invoiced_amount=data.invoiced_amount,
                payment_amount=data.payment_amount,
                settled_amount=data.settled_amount,
                final_balance_estimated=data.final_balance_estimated,
                updated_at=data.updated_at,
                updated_by=data.updated_by
            )
            self.session_manager.session.execute(query)
        else:
            self.session_manager.session.add(data)
        self.session_manager.session.flush()

    def get_available_balance_by_contract(self, filter:FilterContractsByContractId):
        contract_id = filter.contract_id 
        query = select(BalancesContracts,Contract).join(Contract, BalancesContracts.contract_id == Contract.contract_id).where(
                        BalancesContracts.contract_id == contract_id)

        results = self.session_manager.session.exec(query).all()
        formatted_results = []
        for balance_contract, contract in results:

            formatted_results.append({
                "contract_amount": balance_contract.contract_amount,
                "invoiced_amount": balance_contract.invoiced_amount,
                "overbill_authorization": contract.overbill_authorization,
                "overbill_amount": contract.overbill_amount
            })
        return formatted_results

    def billed_amount_contract(self, contract_id):

        if isinstance(self.session_manager, SessionManager):
            session_manager = self.session_manager.session
        else:
            session_manager = self.session_manager

        amount_invoice_query =  (select(
            func.coalesce((func.sum(ContractInvoice.subtotal_amount)), 0)
        )
        .join(Invoices, and_(Invoices.invoice_id == ContractInvoice.invoice_id, Invoices.object_status_id.notin_([Facturas.CANCELADO.value, Facturas.CANCELADA_POR_SUSTITUCION.value])))
        .where(ContractInvoice.contract_id == contract_id)
        )

        amount_invoice = session_manager.exec(amount_invoice_query).all()

        amount_credit_note_query = (
            select(
                func.coalesce((func.sum(CreditNoteInvoice.total_related)), 0)
            )
            .join(Invoices, and_(Invoices.invoice_id == CreditNoteInvoice.invoice_id, Invoices.object_status_id.notin_([Facturas.CANCELADO.value, Facturas.CANCELADA_POR_SUSTITUCION.value])))
            .join(CreditNote, and_(CreditNote.credit_note_id ==  CreditNoteInvoice.credit_note_id, CreditNote.object_status_id.notin_([NotasDeCredito.CANCELADO.value])))
            .join(ContractInvoice, ContractInvoice.invoice_id == Invoices.invoice_id)
            .where(ContractInvoice.contract_id == contract_id)
        )

        amount_credit_note = session_manager.exec(amount_credit_note_query).all()

        billing_amount_contract = amount_invoice[0] - amount_credit_note[0]

        return float(billing_amount_contract)

    def paid_amount_contract(self, contract_id):

        if isinstance(self.session_manager, SessionManager):
            session_manager = self.session_manager.session
        else:
            session_manager = self.session_manager

        paid_amount_contract_query = (
            select(
                func.coalesce(func.sum(PaymentInvoice.amount_related), 0)
            )
            .join(ContractInvoice, and_(ContractInvoice.invoice_id == PaymentInvoice.invoice_id))
            .where(ContractInvoice.contract_id == contract_id)
        )

        paid_amount = session_manager.exec(paid_amount_contract_query).all()

        amount_credit_note_query = (
            select(
                func.coalesce((func.sum(CreditNoteInvoice.subtotal_related)), 0)
            )
            .join(Invoices, and_(Invoices.invoice_id == CreditNoteInvoice.invoice_id, Invoices.object_status_id.notin_([Facturas.CANCELADO.value])))
            .join(CreditNote, and_(CreditNote.credit_note_id ==  CreditNoteInvoice.credit_note_id, CreditNote.object_status_id.notin_([NotasDeCredito.CANCELADO.value])))
            .join(ContractInvoice, ContractInvoice.invoice_id == Invoices.invoice_id)
            .where((ContractInvoice.contract_id == contract_id)&
                (CreditNote.object_status_id != NotasDeCredito.CANCELADO.value) )
        )

        amount_credit_note = session_manager.exec(amount_credit_note_query).all()

        paid_amount_contract = paid_amount[0] + Decimal(amount_credit_note[0])
        paid_amount_contract = round(paid_amount_contract, 2)

        return paid_amount_contract

    def update_paid_billing_amount_contract(self, filters_contracts):

        if isinstance(self.session_manager, SessionManager):
            session_manager = self.session_manager.session
        else:
            session_manager = self.session_manager

        query = select(BalancesContracts).where(BalancesContracts.contract_id == filters_contracts.get("contract_id"))  
        contract_balance_row =  session_manager.exec(query).one_or_none()

        if contract_balance_row:
            if filters_contracts.get("column") == 'invoiced_amount':
                contract_balance_row.invoiced_amount = filters_contracts.get("new_amount")
            else:
                contract_balance_row.payment_amount = filters_contracts.get("new_amount")

            contract_balance_row.updated_by = filters_contracts.get("user")
            contract_balance_row.updated_at = pendulum.now(tz=TZ)
            session_manager.add(contract_balance_row)

    def get_contracts_invoice_id(self, invoice_id):
        try:
            if isinstance(self.session_manager, SessionManager):
                session_manager = self.session_manager.session
            else:
                session_manager = self.session_manager

            query = select(ContractInvoice.contract_id).where(
                ContractInvoice.invoice_id == invoice_id
            )
            contracts = session_manager.exec(query).all()
            return contracts

        except Exception as e:
            logger.error(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")
            return None

    def get_contracts_credit_note_id(self, credit_note_id):
        try:
            if isinstance(self.session_manager, SessionManager):
                session_manager = self.session_manager.session
            else:
                session_manager = self.session_manager

            query = (
                select(ContractInvoice.contract_id)
                .join(CreditNoteInvoice, CreditNoteInvoice.invoice_id == ContractInvoice.invoice_id)
                .distinct()
                .where(CreditNoteInvoice.credit_note_id == credit_note_id)
            )
            
            contracts = session_manager.exec(query).all()
            return contracts

        except Exception as e:
            logger.error(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")
            return None

    def search_contract_for_batch(self, filters: FilterContract):
        query = select(Contract).where(
            and_(Contract.object_status_id == StatusContracts.ACTIVO.value,
                 Contract.subsidiary_id == Subsidiaries.NACIONAL.value))

        if filters.customer_integration_id:
            query = query.where(Contract.customer_integration_id == filters.customer_integration_id)
        elif filters.customer_id:
            query = query.where(
                and_(Contract.customer_id == filters.customer_id,
                     Contract.customer_integration_id.is_(None)))

        if filters.short_name:
            query = query.where(Contract.short_name == filters.short_name)

        results = self.session_manager.session.exec(query).first()

        if not results:
            logger.info("No se encontro contrato.")
            return results
        
        return str(results.contract_id)
    
    def get_contract_for_request(self, filters: FilterContract):
        query = select(Contract).where(
            and_(Contract.object_status_id == StatusContracts.ACTIVO.value,
                 Contract.subsidiary_id == Subsidiaries.NACIONAL.value))
        
        if  filters.short_name:
            query = query.where(Contract.short_name == filters.short_name)

        results = self.session_manager.session.exec(query).first()

        if not results:
            logger.info("No se encontro contrato.")
            return results
        return str(results.contract_id)
    
    def get_contracts_and_invoice(self, invoice_id):
        try:
            if isinstance(self.session_manager, SessionManager):
                session_manager = self.session_manager.session
            else:
                session_manager = self.session_manager

            query = select(
                ContractInvoice.contract_id,
                Contract.business_area_id
                ).join(
                    Contract, Contract.contract_id == ContractInvoice.contract_id, isouter=True
                ).where(
                ContractInvoice.invoice_id == invoice_id
            )
            contracts = session_manager.exec(query).all()
            return contracts

        except Exception as e:
            logger.error(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")
            return None

    def contract_exists_for_invoice(self, invoice_id) -> bool:
        try:
            session = self.session_manager.session

            stmt = (
                select(ContractInvoice)
                .join(Contract, Contract.contract_id == ContractInvoice.contract_id, isouter=True)
                .where(
                    ContractInvoice.invoice_id == invoice_id,
                    ContractInvoice.contract_id.is_not(None) 
                )
            )

            result = session.exec(stmt).first()
            return result is not None

        except Exception as e:
            logger.error(f"Error verificando contract_id para invoice_id={invoice_id}: {e}")
            return False