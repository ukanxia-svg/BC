
from domain.entities.catalogs.cat_motivocancelacion_sat import CatMotivocancelacionSat
from sqlmodel import select

from domain.repositories.base_repository import BaseRepository

class CatMotivoCancelacionSatRepository(BaseRepository):
    def __init__(self, session_manager):
        self.session_manager = session_manager
    
    def get_motivos_cancelacion_sat(self):
        query = select(CatMotivocancelacionSat)

        return self.session_manager.session.exec(query).all()