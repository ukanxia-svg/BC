

from datetime import datetime
from uuid import UUID
from typing import Iterable, List
from sqlmodel import select, update
from sqlmodel import Session
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.orders.order import Order
from domain.entities.orders.order_detail import OrderDetail
from domain.entities.other_income.other_incomes import OtherIncome
from domain.entities.other_income.other_incomes_details import OtherIncomeDetail
from domain.utils.status_enums import Generico
from domain.entities.base_entity import mexico_current_time
from domain.entities.catalogs.Cat_other_incomes_type import CatOtherIncomesType
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.contracts.contracts import Contract
from domain.entities.customers.customers import Customers
from domain.entities.filter import FilterBilling
from domain.repositories.GeneralRepository.GeneralRepository import GeneralRepository


class OtherIncomeRepository(GeneralRepository):
    def __init__(self, session: Session):
        super().__init__(session)
        self.session = session

    def get_other_income(self, filter: FilterBilling) -> list:
        """
        Obtiene otros ingresos según los filtros proporcionados
        """
        date_init = None
        date_end = None
        
        if hasattr(filter, 'date_init') and filter.date_init:
            try:
                date_init = datetime.strptime(filter.date_init, "%d/%m/%Y").date()
            except (ValueError, TypeError):
                raise ValueError(f"Formato de fecha inicial inválido: {filter.date_init}")
        
        if hasattr(filter, 'date_end') and filter.date_end:
            try:
                date_end = datetime.strptime(filter.date_end, "%d/%m/%Y").date()
            except (ValueError, TypeError):
                raise ValueError(f"Formato de fecha final inválido: {filter.date_end}")

        query = select(
            OtherIncomeDetail.other_income_detail_id,
            Customers.customer_id,
            Customers.name.label("customer"),
            Order.description.label("description"),
            OtherIncomeDetail.income_amount.label("amount"),
            OtherIncomeDetail.income_date.label("date"),
            CatOtherIncomesType.name.label("income_type"),
            Contract.contract_id,
            Contract.short_name.label("contract"),
            CatMonedaSat.cat_moneda_sat_id,
            CatMonedaSat.name.label("currency"),
            CatTaxes.cat_tax_id,
            CatTaxes.tax_percentage.label("tax_percentage"),
            ).join(
                OtherIncome, OtherIncomeDetail.other_income_id == OtherIncome.other_income_id
            ).join(
                Order, OtherIncome.order_id == Order.order_id   
            ).join(
                CatOtherIncomesType, OtherIncome.cat_other_incomes_type_id == CatOtherIncomesType.cat_other_incomes_type_id,
            ).join(
                Customers, Order.customer_id == Customers.customer_id
            ).join(
                CatMonedaSat, Order.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id
            ).join(
                CatTaxes, Order.cat_tax_id == CatTaxes.cat_tax_id
            ).join(
                Contract, Order.contract_integration_id == Contract.contract_id, isouter=True
            ).where(
                OtherIncomeDetail.object_status_id == filter.object_status_id
            ).where(
                Order.subsidiary_id == filter.subsidiary_id
            ).where(
                Customers.customer_id == filter.customer_id
            ).where(
                CatOtherIncomesType.is_billable.is_(True)
            ).where(
             OtherIncome.is_invoice.is_not(True)
            ).where(
                OtherIncomeDetail.income_amount > 0
            )
        
        if date_init and date_end:
            query = query.where(OtherIncomeDetail.income_date.between(date_init, date_end))
        elif date_init:
            query = query.where(OtherIncomeDetail.income_date >= date_init)
        elif date_end:
            query = query.where(OtherIncomeDetail.income_date <= date_end)


        results = self.session.exec(query).all()
        return results
    
    
    def update_is_invoiced_by_id(self, other_income_detail_id: UUID, updated_by: str = None) -> bool:
        """
        Actualiza la bandera is_invoice a TRUE para un registro específico en other_incomes
        
        Args:
            other_income_detail_id: ID del detalle de otros ingresos
            updated_by: Usuario que realiza la actualización (opcional)
            
        Returns:
            bool: True si se actualizó correctamente, False si no se encontró el registro
        """
        try:
            update_data = {
                "is_invoice": True,
                "updated_at": mexico_current_time()
            }
            
            if updated_by:
                update_data["updated_by"] = updated_by
            
            statement = (
                update(OtherIncome)
                .where(OtherIncome.other_income_id.in_(
                    select(OtherIncomeDetail.other_income_id)
                    .where(OtherIncomeDetail.other_income_detail_id == other_income_detail_id)
                ))
                .values(**update_data)
            )
            
            result = self.session.exec(statement)
            
            return result.rowcount > 0
            
        except Exception as e:
            self.session.rollback()
            raise ValueError(f"Error al actualizar is_invoice: {str(e)}")
        
    def fetch_other_income_details_linked_to_credit_note(self, credit_note_uuid: str) -> List[OtherIncomeDetail]:
        """Obtiene OtherIncomeDetail ligados a la nota de crédito indicada."""
        return self.session.exec(
            select(OtherIncomeDetail).where(OtherIncomeDetail.credit_note_id == credit_note_uuid)
        ).all()

    def fetch_order_details_linked_to_credit_note(self, credit_note_uuid: str) -> List[OrderDetail]:
        """Obtiene OrderDetail ligados a la nota de crédito indicada."""
        return self.session.exec(
            select(OrderDetail).where(OrderDetail.credit_note_id == credit_note_uuid)
        ).all()

    def fetch_orders_by_ids(self, order_ids: Iterable) -> List[Order]:
        """Obtiene Orders por sus IDs (si la lista está vacía, regresa [])."""
        order_id_list = list(order_ids or [])
        if not order_id_list:
            return []
        return self.session.exec(
            select(Order).where(Order.order_id.in_(order_id_list))
        ).all()

    