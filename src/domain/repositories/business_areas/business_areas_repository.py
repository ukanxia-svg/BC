from sqlalchemy import MetaData, update
from sqlmodel import or_, select, func
from domain.entities.companies.company import Company
from domain.entities.companies.subsidiary import Subsidiaries
from domain.entities.filter import FilterBusinessAreas
from domain.repositories.base_repository import BaseRepository
from domain.entities.catalogs.business_areas import CatBusinessAreasTypes, BusinessAreas, BusinessAreasProducts, CatBusinessLine
from domain.entities.catalogs.subsidiary_companies import SubsidiaryCompanyBusiness, SubsidiaryCompanies

class BusinessAreasRepository(BaseRepository):
    def __init__(self, model, session) -> None:
        super().__init__(model, session)
        self.metadata = MetaData()
        self.session_manager = session
    
    def cat_business_areas_types_add(self, entity: CatBusinessAreasTypes):
        self.session_manager.session.add(entity)
        self.session_manager.session.flush()

    def cat_business_areas_types_update(self, entity: CatBusinessAreasTypes):
        query = update(CatBusinessAreasTypes).where(CatBusinessAreasTypes.cat_business_area_type_id == entity.cat_business_area_type_id).values(
            name = entity.name,
            short_name = entity.short_name,
            description = entity.description,
            object_status_id = entity.object_status_id,
            updated_by = entity.updated_by,
            updated_at = entity.updated_at
        )
        self.session_manager.session.exec(query)
        self.session_manager.session.flush()

    def business_areas_add(self, entity: BusinessAreas):
        self.session_manager.session.add(entity)
        self.session_manager.session.flush()
    
    def business_areas_update(self, entity: BusinessAreas):
        query = update(BusinessAreas).where(BusinessAreas.business_area_id == entity.business_area_id).values(
            name = entity.name,
            short_name = entity.short_name,
            description = entity.description,
            object_status_id = entity.object_status_id,
            cat_business_area_type_id = entity.cat_business_area_type_id,
            updated_by = entity.updated_by,
            updated_at = entity.updated_at
        )
        self.session_manager.session.exec(query)
        self.session_manager.session.flush()
    
    def business_areas_products_create(self, entity: BusinessAreasProducts):
        self.session_manager.session.add(entity)
        self.session_manager.session.flush()

    def business_areas_products_update(self, entity: BusinessAreasProducts):
        query = update(BusinessAreasProducts).where(BusinessAreasProducts.business_area_product_id == entity.business_area_product_id).values(
            business_area_id = entity.business_area_id,
            product_id = entity.product_id,
            object_status_id = entity.object_status_id,
            updated_by = entity.updated_by,
            updated_at = entity.updated_at
        )
        self.session_manager.session.exec(query)
        self.session_manager.session.flush()
    
    def cat_business_line_add(self, cat_business_line: CatBusinessLine):
        self.session_manager.session.add(cat_business_line)
        self.session_manager.session.flush()

    def cat_business_line_update(self, cat_business_line: CatBusinessLine):
        query = update(CatBusinessLine).where(CatBusinessLine.cat_business_line_id == cat_business_line.cat_business_line_id).values(
                name = cat_business_line.name,
                short_name = cat_business_line.short_name,
                long_name = cat_business_line.long_name,
                object_status_id = cat_business_line.object_status_id,
                updated_by = cat_business_line.updated_by,
                updated_at = cat_business_line.updated_at
            )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()
    
    def get_business_area(self, search: FilterBusinessAreas):        
        
        if search:
            query = (
                select(
                    BusinessAreas.business_area_id,
                    BusinessAreas.name.label('business_area_name'),
                    BusinessAreas.short_name.label('business_area_short_name'),
                    Company.name.label('company_name'),
                    Subsidiaries.name.label('subsidiary_name')
                )
                .join(SubsidiaryCompanyBusiness, SubsidiaryCompanyBusiness.business_area_id == BusinessAreas.business_area_id)
                .join(SubsidiaryCompanies, SubsidiaryCompanies.subsidiary_company_id == SubsidiaryCompanyBusiness.subsidiary_company_id)
                .join(Company, Company.company_id == SubsidiaryCompanies.company_id)
                .join(Subsidiaries, Subsidiaries.subsidiary_id == SubsidiaryCompanies.subsidiary_id)
                .where(
                    SubsidiaryCompanies.subsidiary_id == search.subsidiary_id,
                    SubsidiaryCompanies.company_id == search.company_id
                )
            )
            
            if search.search_text:
                search_pattern = f"%{search.search_text.upper().strip()}%"
                query = query.where(
                    or_(
                        func.upper(BusinessAreas.name).like(search_pattern),
                        func.upper(BusinessAreas.short_name).like(search_pattern),
                        func.upper(Company.name).like(search_pattern),
                        func.upper(Subsidiaries.name).like(search_pattern)
                    )
                )
        
        results = self.session_manager.session.exec(query).all()

        formatted_results = [
            {
                "business_area_id": str(result.business_area_id),
                "business_area_name": result.business_area_name,
                "business_area_short_name": result.business_area_short_name,
                "company_name": result.company_name,
                "subsidiary_name": result.subsidiary_name  
            }
            for result in results
        ]

        return formatted_results
