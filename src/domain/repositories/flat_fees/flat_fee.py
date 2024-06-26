from datetime import datetime

from sqlmodel import select
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.contracts.contracts import Contract
from domain.entities.customers.customers import Customers
from domain.entities.filter import FilterBilling
from domain.entities.invoice.flat_fee import CatPeriodTypes, FlatFees
from domain.repositories.base_repository import BaseRepository
from domain.utils.status_enums import FlatFee


class FlatFeeRepository(BaseRepository):
    def __init__(self, model, session) -> None:
        super().__init__(model, session)
        self.session_manager = session
    
    def get_flat_fees(self, filter: FilterBilling):
        date_init = datetime.strptime(filter.date_init, "%d/%m/%Y").date()
        date_end = datetime.strptime(filter.date_end, "%d/%m/%Y").date()

        query = select(
            FlatFees.flat_fee_id.label("id"),
            Customers.name.label("customer_name"),
            Contract.short_name.label("contract_name"),
            CatMonedaSat.name.label("currency_name"),
            Contract.amount,
            CatTaxes.tax_number,
            FlatFees.flat_fee_amount,
            CatPeriodTypes.name.label("period_type"),
            FlatFees.date_payment
        ).join(
            FlatFees, Contract.contract_id == FlatFees.contract_id, isouter=True
        ).join(
            Customers, Contract.customer_id == Customers.customer_id, isouter=True
        ).join(
            CatMonedaSat, Contract.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id, isouter=True #Moneda
        ).join(
            CatPeriodTypes, FlatFees.cat_period_type_id == CatPeriodTypes.cat_period_type_id, isouter=True
        ).join(
            CatTaxes, Contract.cat_tax_id == CatTaxes.cat_tax_id, isouter=True
        ).where(
            FlatFees.date_payment.between(date_init, date_end)
        ).where(
            FlatFees.object_status_id == FlatFee.ACTIVO.value
        ).where(
            Contract.customer_id == filter.customer_id
        )

        if(filter.contract_id):
            query = query.where(Contract.contract_id == filter.contract_id)
        if(filter.company_id):
            query = query.where(Contract.company_id == filter.company_id)
        if(filter.subsidiary_id):
            query = query.where(Contract.subsidiary_id == filter.subsidiary_id)

        return self.session_manager.session.exec(query).all()
    
    def create_flat_fee(self, data: FlatFees):
        self.session_manager.session.add(data)