from typing import Optional
from sqlalchemy import MetaData
from sqlmodel import or_, select, func
from domain.entities.companies.company import Company
from domain.entities.companies.subsidiary import Subsidiaries
from domain.entities.filter import FilterBusinessAreas
from domain.repositories.base_repository import BaseRepository
from domain.entities.catalogs.business_areas import *
from domain.entities.catalogs.subsidiary_companies import *

class BusinessAreasRepository(BaseRepository):
    def __init__(self, model, session) -> None:
        super().__init__(model, session)
        self.metadata = MetaData()
        self.session_manager = session
    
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
            .join(SubsidiaryCompanyBusiness, SubsidiaryCompanyBusiness.business_area_id ==  BusinessAreas.business_area_id, isouter=True)
            .join(SubsidiaryCompanies, SubsidiaryCompanies.subsidiary_company_id == SubsidiaryCompanyBusiness.subsidiary_company_id, isouter=True)
            .join(Company, Company.company_id == SubsidiaryCompanies.company_id)
            .join(Subsidiaries, Subsidiaries.subsidiary_id == SubsidiaryCompanies.subsidiary_id)
            .where(Company.company_id == search.company_id and Subsidiaries.subsidiary_id == search.subsidiary_id)
            )
            
            if search.search_text:
                search_pattern = f"%{search.search_text.upper().strip()}%"
                query = query.where(or_(func.upper(BusinessAreas.name).like(search_pattern)))
        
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