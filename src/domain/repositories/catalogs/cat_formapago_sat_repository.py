from sqlmodel import select
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat

class CatFormaPagoRepository:
    def __init__(self, session_manager):
        self.session = session_manager.session

    def get_id_by_short_name(self, short_name: str):
        result = self.session.execute(
            select(CatFormaPagoSat).where(CatFormaPagoSat.short_name == short_name.strip().upper())
        ).scalar_one_or_none()

        return result.cat_formapago_sat_id if result else None