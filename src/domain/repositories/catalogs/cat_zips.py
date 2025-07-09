from sqlalchemy import update
from sqlmodel import select
from domain.entities.catalogs.cat_zips import CatZips
from infrastructure.session_manager import SessionManager


class CatZipsRepository:
    def __init__(self, session_manager: SessionManager):
        self.session_manager = session_manager

    def cat_zip_add(self, zip_data: CatZips):
        self.session_manager.session.add(zip_data)
        self.session_manager.session.flush()
    
    def cat_zip_update(self, zip_data: CatZips):
        query = select(CatZips).where(CatZips.cat_zip_id == zip_data.cat_zip_id)
        zip = self.session_manager.session.exec(query).all()
        if zip:
            query = update(CatZips).where(CatZips.cat_zip_id == zip_data.cat_zip_id).values(
                zip_code=zip_data.zip_code,
                cat_municipality_id=zip_data.cat_municipality_id,
                object_status_id=zip_data.object_status_id,
                updated_by=zip_data.updated_by,
                updated_at=zip_data.updated_at
            )
            self.session_manager.session.exec(query)
            self.session_manager.session.flush()
        else:
            raise Exception(f"Codigo postal {zip_data} no encontrado")
        
    def get_cat_zip_invoice_request(self, zip_code):
        query = select(CatZips).where(CatZips.zip_code == zip_code)
        result = self.session_manager.session.exec(query).first()
        if not result:
            raise ValueError(f"No se encontro resultado con ese zip_code")
        return result