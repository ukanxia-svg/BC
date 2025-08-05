from sqlalchemy import update
from sqlmodel import select, or_
from domain.entities.catalogs.cat_neighborhoods import CatNeighborhoods
from infrastructure.session_manager import SessionManager

class CatNighborhoodsRepository:
    def __init__(self, session_manager: SessionManager):
        self.session_manager = session_manager
    
    def cat_neighborhood_add(self, cat_neighborhood: CatNeighborhoods):
        self.session_manager.session.add(cat_neighborhood)
        self.session_manager.session.flush()
    
    def cat_neighborhood_update(self, cat_neighborhood: CatNeighborhoods):
        query = select(CatNeighborhoods).where(CatNeighborhoods.cat_neighborhood_id == cat_neighborhood.cat_neighborhood_id)
        neighborhood = self.session_manager.session.exec(query).all()
        if neighborhood:
            query = update(CatNeighborhoods).where(CatNeighborhoods.cat_neighborhood_id == cat_neighborhood.cat_neighborhood_id).values(
                name=cat_neighborhood.name,
                short_name=cat_neighborhood.short_name,
                long_name=cat_neighborhood.long_name,
                cat_zip_id=cat_neighborhood.cat_zip_id,
                object_status_id=cat_neighborhood.object_status_id,
                updated_at=cat_neighborhood.updated_at,
                updated_by=cat_neighborhood.updated_by
            )
            self.session_manager.session.exec(query)
            self.session_manager.session.flush()
        else:
            raise Exception(f"Colonia cat_neighborhood_id={cat_neighborhood.cat_neighborhood_id} no encontrada")
        
    def get_cat_neighborhood_invoice_request(self, neighborhood):
        query = select(CatNeighborhoods).where(
            or_(
                CatNeighborhoods.name == neighborhood,
                CatNeighborhoods.short_name == neighborhood
            )
        )
        result = self.session_manager.session.exec(query).first()
        if not result:
            raise ValueError(f"No se encontro relacion con la Colonia")
        return result
