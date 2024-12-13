from sqlalchemy import update
from sqlmodel import select
from domain.entities.catalogs.cat_regions import CatRegions
from infrastructure.session_manager import SessionManager


class CatRegionsRepository:
    def __init__(self, session_manager: SessionManager):
        self.session_manager = session_manager

    def cat_regions_add(self, cat_regions: CatRegions):
        self.session_manager.session.add(cat_regions)
        self.session_manager.session.flush()

    def cat_regions_update(self, cat_regions: CatRegions):
        query = select(CatRegions).where(CatRegions.cat_region_id == cat_regions.cat_region_id)
        result = self.session_manager.session.exec(query).all()
        if result:
            query = update(CatRegions).where(CatRegions.cat_region_id == cat_regions.cat_region_id).values(
                name=cat_regions.name,
                short_name=cat_regions.short_name,
                long_name=cat_regions.long_name,
                object_status_id=cat_regions.object_status_id,
                updated_by=cat_regions.updated_by,
                updated_at=cat_regions.updated_at
            )
            self.session_manager.session.exec(query)
            self.session_manager.session.flush()
        else:
            raise Exception(f"Region cat_region_id={cat_regions.cat_region_id} no encontrada")