from sqlmodel import select
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat

class CatFormaPagoRepository:
    def __init__(self, session_manager):
        self.session = session_manager.session

    def get_id_by_short_name(self, short_name: str):
        return self.session.execute(
            select(CatFormaPagoSat.cat_formapago_sat_id)
            .where(
                CatFormaPagoSat.short_name == short_name.strip().upper(),
                CatFormaPagoSat.formapago_sat.isnot(None)
            )
            .limit(1)
        ).scalar_one_or_none()