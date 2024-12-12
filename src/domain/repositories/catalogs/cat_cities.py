from sqlalchemy import update
from sqlmodel import select
from domain.entities.catalogs.cat_cities import CatCities
from infrastructure.session_manager import SessionManager


class CatCitiesRepository:
    def __init__(self, session_manager: SessionManager):
        self.session_manager = session_manager

    def cat_city_add(self, city):
        self.session_manager.session.add(city)
        self.session_manager.session.flush()

    def cat_city_update(self, city):
        query = select(CatCities).where(CatCities.cat_city_id == city.cat_city_id)
        result = self.session_manager.session.exec(query).all()
        if result:
            query = update(CatCities).where(CatCities.cat_city_id == city.cat_city_id).values(
                name=city.name,
                short_name=city.short_name,
                long_name=city.long_name,
                cat_state_id=city.cat_state_id,
                object_status_id=city.object_status_id,
            )
            self.session_manager.session.exec(query)
            self.session_manager.session.flush()
        else:
            raise Exception("Ciudad no encontrada")