from datetime import datetime
from venv import logger

from domain.entities.invoice.other_income import OtherIncomesDetails
from domain.entities.orders.orders import OrderDetails, Orders
from sqlmodel import select
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.contracts.contracts import Contract
from domain.entities.customers.customers import Customers
from domain.entities.filter import FilterBilling
from domain.repositories.base_repository import BaseRepository
from domain.utils.response_message import ErrorMessage
from domain.utils.status_enums import Generico


class OrdersRepository(BaseRepository):
    def __init__(self, model, session) -> None:
        super().__init__(model, session)
        self.session_manager = session
    
    def create_order(self, data: Orders):
        self.session_manager.session.add(data)

    def update_orders_and_other_incomes_details(self, credit_note_id):

        try:
            session = self.session_manager.session

            stmt = (
                select(OrderDetails, Orders, OtherIncomesDetails)
                .join(Orders, Orders.order_id == OrderDetails.order_id)
                .join(OtherIncomesDetails, OtherIncomesDetails.order_id == Orders.order_id)
                .where(OrderDetails.credit_note_id == credit_note_id)
            )
            results = session.exec(stmt).all()

            if not results:
                return

            for order_details, order, other_income in results:
                order.object_status_id = Generico.INACTIVO.value
                order_details.object_status_id = Generico.INACTIVO.value
                other_income.object_status_id = Generico.INACTIVO.value

            session.commit()
            logger.info(f"Actualizados a INACTIVO registros con credit_note_id={credit_note_id}")

        except Exception as e:
            logger.error(f"Error actualizando estatus: {e}")
            session.rollback()
