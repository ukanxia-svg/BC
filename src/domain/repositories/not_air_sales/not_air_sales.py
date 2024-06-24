from sqlmodel import select

from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.contracts.contracts import Contract
from domain.entities.customers.customers import Customers
from domain.entities.invoice.not_air_sales import NotAirSaleDetails, NotAirSales

class NotAirSalesRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def add_not_air_sale(self, sale: NotAirSales):
        self.session_manager.add(sale)

    def sales_get(self) -> None:
        query = select(
            Customers.name.label("customer_name"),
            Contract.short_name,
            CatMonedaSat.name.label("currency_name"),
            NotAirSaleDetails.not_air_sale_amount,
            NotAirSales.iva_cat_taxes_id,
            NotAirSaleDetails.name.label("currency_details_name"),
            NotAirSaleDetails.date_not_air_sale_detail
        ).join(
            NotAirSaleDetails, NotAirSales.not_air_sale_id == NotAirSaleDetails.not_air_sale_id
        ).join(
            Contract, NotAirSales.contract_id == Contract.contract_id
        ).join(
            CatMonedaSat, Contract.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id, isouter=True
        ).join(
            Customers, Customers.customer_id == Contract.customer_id,
        ).where(
            NotAirSales.object_status_id == "f01c61a4-bff8-404a-b430-e49243204bda"
        ).where(
            NotAirSaleDetails.is_invoiced == False
        )

        return self.session_manager.session.exec(query).all()