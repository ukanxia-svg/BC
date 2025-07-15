from sqlalchemy import update
from sqlmodel import select, or_
from domain.entities.catalogs.cat_countries import CatCountries
from infrastructure.session_manager import SessionManager


class CatCountriesRepository:
    def __init__(self, session_manager: SessionManager):
        self.session_manager = session_manager

    def cat_countries_add(self, country: CatCountries):
        self.session_manager.session.add(country)
        self.session_manager.session.flush()

    def cat_countries_update(self, country: CatCountries):
        query = select(CatCountries).where(CatCountries.cat_country_id == country.cat_country_id)
        result = self.session_manager.session.exec(query).all()
        if result:
            query = update(CatCountries).where(CatCountries.cat_country_id == country.cat_country_id).values(
                name=country.name,
                short_name=country.short_name,
                long_name=country.long_name,
                sap_key=country.sap_key,
                sat_key=country.sat_key,
                zip_format=country.zip_format,
                grouping=country.grouping,
                nationality=country.nationality,
                cat_region_id=country.cat_region_id,
                object_status_id=country.object_status_id,
                updated_at=country.updated_at,
                updated_by=country.updated_by
            )
            self.session_manager.session.exec(query)
            self.session_manager.session.flush()
        else:
            raise Exception(f"Pais cat_country_id={country.cat_country_id} no encontrado")
    
    def get_cat_countries_invoice_request(self, country):
        query = select(CatCountries).where(
            or_(
                CatCountries.name == country,
                CatCountries.short_name == country
            )
        )
        result = self.session_manager.session.exec(query).first()
        if not result:
            raise ValueError(f"No se encontro ciudad que coincida")
        return result
