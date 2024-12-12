from sqlalchemy import update
from sqlmodel import select
from domain.entities.catalogs.cat_countries import CatCountries
from infrastructure.session_manager import SessionManager


class CatCountriesRepository:
    def __init__(self, session_manager: SessionManager):
        self.session_manager = session_manager

    def cat_countries_add(self, country: CatCountries):
        self.session_manager.session.add(country)
        self.session_manager.session.flush()

    def cat_countries_update(self, country: CatCountries):
        query = select(CatCountries).where(CatCountries.cat_country_id == country.country_id)
        result = self.session_manager.session.exec(query).all()
        if result:
            query = update(CatCountries).where(CatCountries.cat_country_id == country.country_id).values(
                name=country.name,
                short_name=country.short_name,
                long_name=country.long_name,
                sap_key=country.sap_key,
                sat_key=country.sat_key,
                zip_format=country.zip_format,
                grouping=country.grouping,
            )
            self.session_manager.session.exec(query)
            self.session_manager.session.flush()
        else:
            raise Exception("Pais no encontrado")