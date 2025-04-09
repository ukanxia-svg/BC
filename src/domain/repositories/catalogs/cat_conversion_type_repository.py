from datetime import date
from decimal import Decimal
import uuid
from sqlalchemy import UUID
from sqlmodel import select
from domain.entities.catalogs.cat_conversion_type import cat_conversion_type
from domain.entities.catalogs.cat_daily_exchange_rate import cat_daily_exchange_rate
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.filter import FilterConversionType
from domain.repositories.base_repository import BaseRepository
from typing import Optional

class Conversion_Type_Repository(BaseRepository):
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
    

    def search_conversion_type(self, filters: Optional[FilterConversionType] = None):
        if filters.cat_conversion_type_id != None:
            query = select(cat_conversion_type).where(cat_conversion_type.cat_conversion_type_id == filters.cat_conversion_type_id)
        else:
            query = select(cat_conversion_type)
     
        results = self.session_manager.session.exec(query).all()

        return results
    
    def get_conversion_value_by_currency(self, conversion_type_id: str):
        
        query_conversion = select(cat_conversion_type).where(cat_conversion_type.cat_conversion_type_id == conversion_type_id)
        conversion = self.session_manager.session.exec(query_conversion).first()
        
        name_conversion_type = conversion.name
        
        if name_conversion_type == 'SIN CAMBIOS':
            return '1'
        
        from_currency, to_currency = name_conversion_type.split(" - ")

        query_to = select(CatMonedaSat.cat_moneda_sat_id).where(CatMonedaSat.short_name == to_currency)
        moneda_to = self.session_manager.session.exec(query_to).first()

        query_to_rate = select(cat_daily_exchange_rate.exchange_rate_value).where(
            cat_daily_exchange_rate.cat_moneda_sat_id == moneda_to,
            cat_daily_exchange_rate.exchange_rate_date == date.today()
        )
        to_rate = self.session_manager.session.exec(query_to_rate).first()
        
        to_value = Decimal(to_rate)
        
        return str(round(to_value, 6))