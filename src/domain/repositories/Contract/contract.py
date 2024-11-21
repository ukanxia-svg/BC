from sqlalchemy import update
from sqlmodel import and_, select
from domain.entities.contracts.contracts import Contract
from domain.entities.contracts.balances_contracts import balances_contracts
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat

from domain.entities.filter import FilterContract
from domain.entities.filter import FilterContractsInvoiceByInvoiceId
from domain.entities.filter import FilterContractsByContractId
from domain.entities.invoice import contract_invoice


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
                balances_contracts.contract_amount,
                balances_contracts.invoiced_amount,
                balances_contracts.payment_amount,
                balances_contracts.settled_amount,
                balances_contracts.final_balance_estimated,
                CatTaxes.cat_tax_id,
                CatTaxes.short_name.label('cat_tax_name'),
                CatTaxes.tax_number,
                CatMonedaSat.cat_moneda_sat_id,
                CatMonedaSat.short_name.label('cat_moneda_name')
            )
            .join(balances_contracts, Contract.contract_id == balances_contracts.contract_id, isouter=True)
            .join(CatTaxes, Contract.cat_tax_id == CatTaxes.cat_tax_id, isouter=True)
            .join(CatMonedaSat, Contract.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id)
            .where(Contract.customer_id == filters.customer_id)
            .where(Contract.company_id == filters.company_id)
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
                "tax_number": contract.tax_number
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
            .join(balances_contracts, Contract.contract_id == balances_contracts.contract_id, isouter=True)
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

    def get_contract_invoiced_amount(self, field_name, value):
        field = getattr(balances_contracts, field_name)
        query = select(
            balances_contracts.contract_amount,
            balances_contracts.invoiced_amount,
            Contract.overbill_authorization,
            Contract.overbill_amount,
            Contract.short_name
        ).join(
            Contract, Contract.contract_id == balances_contracts.contract_id
        ).where(
            field == value
        )

        results = self.session_manager.session.exec(query).all()
        formatted_results = [
            {
                "contract_amount": balance.contract_amount,
                "invoiced_amount": balance.invoiced_amount,
                "overbill_authorization": bool(balance.overbill_authorization),
                "overbill_amount": balance.overbill_amount,
                "contract_name": balance.short_name,
            }
            for balance in results
        ]
        return formatted_results

    def update_invoiced_amount_balance_contract(self, contract_id, amount_to_bill):
        query = update(balances_contracts).where(balances_contracts.contract_id == contract_id).values(
            invoiced_amount=balances_contracts.invoiced_amount + amount_to_bill)
        self.session_manager.session.execute(query)

    def contract_invoice_add(self, entity: contract_invoice):
        self.session_manager.session.add(entity)
    
    def create_contract(self, data: Contract):
        self.session_manager.session.add(data)
        self.session_manager.session.flush()

    def update_contract(self, data: Contract):
        query = select(Contract).where(Contract.contract_id == data.contract_id)
        exists_contract = self.session_manager.session.exec(query).all()
        if not exists_contract:
            raise Exception("Contract not found")
        
        query = update(Contract).where(Contract.contract_id == data.contract_id).values(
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
            cat_invoice_group_id=data.cat_invoice_group_id,
            cat_moneda_sat_id=data.cat_moneda_sat_id,
            begin_date=data.begin_date,
            end_date=data.end_date,
            year=data.year,
            amount=data.amount,
            comments=data.comments,
            overbill_authorization=data.overbill_authorization,
            overbill_amount=data.overbill_amount
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()

    def add_contract_balance(self, data: balances_contracts):
        query = select(balances_contracts).where(balances_contracts.contract_id == data.contract_id)
        exists_balance = self.session_manager.session.exec(query).all()
        if exists_balance:
            query = update(balances_contracts).where(balances_contracts.contract_id == data.contract_id).values(
                contract_amount=data.contract_amount,
                invoiced_amount=data.invoiced_amount,
                payment_amount=data.payment_amount,
                settled_amount=data.settled_amount,
                final_balance_estimated=data.final_balance_estimated
            )
            self.session_manager.session.execute(query)
        else:
            self.session_manager.session.add(data)
        self.session_manager.session.flush()

    def get_available_balance_by_contract(self, filter:FilterContractsByContractId):
        contract_id = filter.contract_id 
        query = select(balances_contracts.contract_amount, balances_contracts.invoiced_amount).where(
                        balances_contracts.contract_id == contract_id)

        results = self.session_manager.session.exec(query).all()
        formatted_results = [
            {               
                "contract_amount": balance.contract_amount,
                "invoiced_amount": balance.invoiced_amount,
            }
            for balance in results
        ]
        return formatted_results
