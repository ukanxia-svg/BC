from sqlalchemy import update
from sqlmodel import select, or_
from domain.entities.catalogs.cat_cities import CatCities
from infrastructure.session_manager import SessionManager


class CatCitiesRepository:
    def __init__(self, session_manager: SessionManager):
        self.session_manager = session_manager

    def cat_city_add(self, city: CatCities):
        self.session_manager.session.add(city)
        self.session_manager.session.flush()

    def cat_city_update(self, city: CatCities):
        query = select(CatCities).where(CatCities.cat_city_id == city.cat_city_id)
        result = self.session_manager.session.exec(query).all()
        if result:
            query = update(CatCities).where(CatCities.cat_city_id == city.cat_city_id).values(
                name=city.name,
                short_name=city.short_name,
                long_name=city.long_name,
                cat_state_id=city.cat_state_id,
                object_status_id=city.object_status_id,
                updated_by=city.updated_by,
                updated_at=city.updated_at
            )
            self.session_manager.session.exec(query)
            self.session_manager.session.flush()
        else:
            raise Exception(f"Ciudad {city.cat_city_id} no encontrada")
    
    def get_city_invoice_request(self, city):
        query = select(CatCities).where(
            or_(
                CatCities.name == city,
                CatCities.short_name == city,
            )
        )
        result = self.session_manager.session.exec(query).first()
        if not result:
            raise ValueError(f"No se encontro relacion con la ciudad")
        return result