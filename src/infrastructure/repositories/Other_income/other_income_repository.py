

from datetime import datetime
from uuid import UUID
from sqlmodel import select, update
from sqlmodel import Session
from domain.entities.Orders.Order import Order
from domain.entities.Orders.Order_detail import OrderDetail
from domain.entities.Other_Income.other_incomes_details import OtherIncomeDetail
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
            Customers.name.label("customer"),
            OtherIncomeDetail.description_detail.label("description"),
            OtherIncomeDetail.other_income_detail_amount.label("amount"),
            OtherIncomeDetail.other_income_detail_date.label("date"),
            CatOtherIncomesType.name.label("income_type"),
            Contract.short_name.label("contract"),
            CatMonedaSat.name.label("currency")
            ).join(
                OrderDetail, OtherIncomeDetail.order_detail_id == OrderDetail.order_detail_id
            ).join(
                Order, OrderDetail.order_id == Order.order_id   
            ).join(
                CatOtherIncomesType, OrderDetail.cat_other_incomes_type_id == CatOtherIncomesType.cat_other_incomes_type_id,
            ).join(
                Customers, Order.customer_id == Customers.customer_id
            ).join(
                CatMonedaSat, OrderDetail.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id
            ).join(
                Contract, OrderDetail.contract_integration_id == Contract.contract_id, isouter=True
            ).where(
                OtherIncomeDetail.object_status_id == filter.object_status_id
            ).where(
                Order.subsidiary_id == filter.subsidiary_id
            ).where(
                Customers.customer_id == filter.customer_id
            ).where(
                CatOtherIncomesType.is_billable.is_(True)
            ).where(
             OtherIncomeDetail.is_invoiced.is_not(True)
            ).where(
                OtherIncomeDetail.other_income_detail_amount > 0
            )
        
        if date_init and date_end:
            query = query.where(OtherIncomeDetail.begin_date.between(date_init, date_end))
        elif date_init:
            query = query.where(OrderDetail.begin_date >= date_init)
        elif date_end:
            query = query.where(OtherIncomeDetail.begin_date <= date_end)


        results = self.session.exec(query).all()
        return results
    
    
    def update_is_invoiced_by_id(self, other_income_detail_id: UUID, updated_by: str = None) -> bool:
        """
        Actualiza la bandera is_invoiced a TRUE para un registro específico
        
        Args:
            other_income_detail_id: ID del detalle de otros ingresos
            updated_by: Usuario que realiza la actualización (opcional)
            
        Returns:
            bool: True si se actualizó correctamente, False si no se encontró el registro
        """
        try:
            update_data = {
                "is_invoiced": True,
                "updated_at": mexico_current_time()
            }
            
            if updated_by:
                update_data["updated_by"] = updated_by
            
            statement = (
                update(OtherIncomeDetail)
                .where(OtherIncomeDetail.other_income_detail_id == other_income_detail_id)
                .values(**update_data)
            )
            
            result = self.session.exec(statement)
            
            return result.rowcount > 0
            
        except Exception as e:
            self.session.rollback()
            raise ValueError(f"Error al actualizar is_invoiced: {str(e)}")