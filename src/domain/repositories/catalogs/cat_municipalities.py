from sqlalchemy import update
from sqlmodel import select
from domain.entities.catalogs.cat_municipalities import CatMunicipalities
from infrastructure.session_manager import SessionManager


class CatMunicipalitiesRepository:
    def __init__(self, session_manager: SessionManager):
        self.session_manager = session_manager
    
    def cat_municipality_add(self, municipality_data):
        self.session_manager.session.add(municipality_data)
        self.session_manager.session.flush()

    def cat_municipality_update(self, municipality_data):
        query = select(CatMunicipalities).where(CatMunicipalities.id == municipality_data.id)
        municipality = self.session_manager.session.exec(query).all()
        if municipality:
            query = update(CatMunicipalities).where(CatMunicipalities.id == municipality_data.id).values(
                name=municipality_data.name,
                short_name=municipality_data.short_name,
                long_name=municipality_data.long_name,
                cat_city_id=municipality_data.cat_city_id,
                object_status_id=municipality_data.object_status_id,
                updated_by=municipality_data.updated_by,
                updated_at=municipality_data.updated_at
            )
            self.session_manager.session.exec(query)
            self.session_manager.session.flush()
        else:
            raise Exception("Municipio no encontrado")