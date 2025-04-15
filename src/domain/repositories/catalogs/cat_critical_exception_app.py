from typing import Optional
from sqlalchemy import update
from sqlmodel import select
from domain.entities.catalogs.cat_critical_exception_app import CatCriticalExceptionApp
from infrastructure.session_manager import SessionManager

class CatCriticalExceptionAppRepository:
    def __init__(self, session_manager: SessionManager):
        self.session_manager = session_manager

    def get_cat_critical_exception_app_by_id(self, cat_critical_exception_app_name: Optional[str] = None):
        query = select(CatCriticalExceptionApp)

        if cat_critical_exception_app_name and cat_critical_exception_app_name.strip():
            query = query.where(CatCriticalExceptionApp.name == cat_critical_exception_app_name)

        results = self.session_manager.session.exec(query).all()

        return [result.model_dump() for result in results]
    
    def get_cat_critical_exception_app_by_name(self, cat_critical_exception_app_id: Optional[str] = None):
        query = select(CatCriticalExceptionApp)

        if cat_critical_exception_app_id:
            query = query.where(CatCriticalExceptionApp.id == cat_critical_exception_app_id)

        results = self.session_manager.session.exec(query).all()

        return [result.model_dump() for result in results]