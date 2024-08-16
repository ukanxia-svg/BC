from datetime import datetime
from sqlmodel import select

from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.contracts.contracts import Contract
from domain.entities.customers.customers import Customers
from domain.entities.filter import FilterBilling
from domain.entities.invoice.not_air_sales import CatNotAirSaleTypes, NotAirSaleDetails, NotAirSaleInvoices, NotAirSales
from domain.utils.status_enums import NotAir

class NotAirSalesRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def add_not_air_sales_invoice(self, sale: NotAirSaleInvoices):
        self.session_manager.session.add(sale)

    def sales_get(self, filter: FilterBilling) -> None:
        date_init = datetime.strptime(filter.date_init, "%d/%m/%Y").date()
        date_end = datetime.strptime(filter.date_end, "%d/%m/%Y").date()

        query = select(
            NotAirSales.not_air_sale_id,
            NotAirSales.cat_not_air_sale_type_id,
            NotAirSaleDetails.not_air_sale_detail_id.label("id"),
            Customers.name.label("customer_name"),
            Contract.short_name,
            Contract.contract_id,
            CatMonedaSat.name.label("currency_name"),
            CatMonedaSat.cat_moneda_sat_id,
            NotAirSaleDetails.not_air_sale_amount,
            CatTaxes.tax_number,
            CatTaxes.cat_tax_id,
            NotAirSaleDetails.name.label("details_name"),
            NotAirSaleDetails.date_not_air_sale_detail,
            CatNotAirSaleTypes.is_billable,
            CatNotAirSaleTypes.name.label("sale_type_name")
        ).select_from(
            NotAirSales
        ).join(
            NotAirSaleDetails, NotAirSales.not_air_sale_id == NotAirSaleDetails.not_air_sale_id, isouter=True
        ).join(
            Contract, NotAirSales.contract_id == Contract.contract_id, isouter=True
        ).join(
            CatMonedaSat, NotAirSales.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id, isouter=True
        ).join(
            Customers, Customers.customer_id == NotAirSales.customer_id, isouter=True
        ).join(
            CatTaxes, NotAirSales.iva_cat_taxes_id == CatTaxes.cat_tax_id, isouter=True
        ).join(
            CatNotAirSaleTypes, CatNotAirSaleTypes.cat_not_air_sale_type_id == NotAirSales.cat_not_air_sale_type_id
        ).where(
            NotAirSales.object_status_id == NotAir.ACTIVO.value
        ).where(
            NotAirSaleDetails.is_billed == False
        ).where(
            NotAirSaleDetails.date_not_air_sale_detail.between(date_init, date_end)
        ).where(
            CatNotAirSaleTypes.is_billable == True
        ).where(
            NotAirSaleDetails.not_air_sale_amount > 0
        )

        return self.session_manager.session.exec(query).all()
    
    def set_sale_to_billed(self, sales_detail_id):
        query = select(NotAirSaleDetails).where(
            NotAirSaleDetails.not_air_sale_detail_id == sales_detail_id
        )
        currSale = self.session_manager.session.exec(query).one()

        currSale.is_billed = True

        self.session_manager.session.add(currSale)
        self.session_manager.session.commit()
        self.session_manager.session.refresh(currSale)