from turtle import update
from sqlmodel import select
from domain.entities.catalogs.cat_zips import CatZips
from infrastructure.session_manager import SessionManager


class CatZipsRepository:
    def __init__(self, session_manager: SessionManager):
        self.session_manager = session_manager

    def cat_zip_add(self, zip_data):
        self.session_manager.session.add(zip_data)
        self.session_manager.session.flush()
    
    def cat_zip_update(self, zip_data):
        query = select(CatZips).where(CatZips.id == zip_data.id)
        zip = self.session_manager.session.exec(query).all()
        if zip:
            query = update(CatZips).where(CatZips.id == zip_data.id).values(
                zip_code=zip_data.zip_code,
                cat_municipality_id=zip_data.cat_municipality_id,
                object_status_id=zip_data.object_status_id,
                updated_by=zip_data.updated_by,
                updated_at=zip_data.updated_at
            )
            self.session_manager.session.exec(query)
            self.session_manager.session.flush()
        else:
            raise Exception("Codigo postal no encontrado")