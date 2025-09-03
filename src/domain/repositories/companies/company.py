from sqlalchemy import Integer, MetaData, update
from domain.entities.catalogs.subsidiary_companies import SubsidiaryCompanies, SubsidiaryCompanyBusiness
from domain.entities.companies.company import Company, CompanyNames, CompanyNamesRegimen
from domain.entities.catalogs.cat_series import CatSeries
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.companies.products import Products
from domain.repositories.base_repository import BaseRepository
from domain.entities.filter import FilterCompanySeries
from sqlmodel import bindparam, select, or_, func, and_
from typing import List, Optional
from domain.entities.catalogs.business_areas import BusinessAreas
from domain.utils.status_enums import Generico, DocumentTypes
from domain.utils.constants import Subsidiaries
import logging

from infrastructure.session_manager import SessionManager
logger = logging.getLogger(__name__)

class CompanyRepository(BaseRepository):
    def __init__(self, model, session) -> None:
        super().__init__(model, session)
        self.metadata = MetaData()
        self.session_manager = session

    def list_companies_with_series_filters(
        self,
        company_data: Optional[str] = None,
        cat_document_type_id=None,
        is_electronic=None,
        object_status_id=None,
        company_id=None,
    ):
        """
        Lista compañías con filtros de series.
        """
        # Construir la consulta base
        stmt = self._build_base_query(
            cat_document_type_id, is_electronic, object_status_id
        )
        
        # Aplicar filtros adicionales
        stmt = self._apply_company_filters(stmt, company_data, company_id)
        
        # Ejecutar consulta
        results = self._execute_query(stmt, company_data)
        
        # Formatear resultados
        return self._format_company_results(results)

    def _build_base_query(self, cat_document_type_id, is_electronic, object_status_id):
        """Construye la consulta base con joins y condiciones de series."""
        series_join_conds = self._build_series_join_conditions(
            cat_document_type_id, is_electronic, object_status_id
        )
        
        return (
            select(Company, CatRegimenfiscalSat, CatSeries)
            .join(CatRegimenfiscalSat, isouter=True)
            .join(CatSeries, and_(*series_join_conds), isouter=True)
        )

    def _build_series_join_conditions(self, cat_document_type_id, is_electronic, object_status_id):
        """Construye las condiciones de join para series."""
        conditions = [CatSeries.company_id == Company.company_id]
        
        if cat_document_type_id is not None:
            conditions.append(CatSeries.cat_document_type_id == cat_document_type_id)
        
        if is_electronic is not None:
            is_elec_bool = self._parse_electronic_flag(is_electronic)
            conditions.append(CatSeries.is_electronic == is_elec_bool)
        
        if object_status_id is not None:
            conditions.append(CatSeries.object_status_id == object_status_id)
        
        return conditions

    def _parse_electronic_flag(self, is_electronic):
        """Convierte el flag is_electronic a booleano."""
        if isinstance(is_electronic, bool):
            return is_electronic
        return str(is_electronic).strip().lower() == "true"

    def _apply_company_filters(self, stmt, company_data, company_id):
        """Aplica filtros adicionales de compañía."""
        where_clauses = []
        
        if company_id is not None:
            where_clauses.append(Company.company_id == company_id)
        
        if company_data:
            where_clauses.append(Company.name.ilike(bindparam("company_data")))
        
        if where_clauses:
            stmt = stmt.where(and_(*where_clauses))
        
        return stmt

    def _execute_query(self, stmt, company_data):
        """Ejecuta la consulta con o sin parámetros."""
        if not company_data:
            return self.session_manager.session.exec(stmt).all()
        
        params = {"company_data": f"%{company_data.strip()}%"}
        return self.session_manager.session.exec(stmt, params).all()

    def _format_company_results(self, results):
        """Formatea los resultados de la consulta en la estructura deseada."""
        formatted_companies = {}
        
        for company, regimen, series in results:
            comp_id = str(company.company_id)
            
            # Crear entrada de compañía si no existe
            if comp_id not in formatted_companies:
                formatted_companies[comp_id] = self._create_company_entry(company, regimen)
            
            # Agregar serie si existe
            if series:
                series_data = self._create_series_entry(series)
                formatted_companies[comp_id]["series"].append(series_data)
        
        return list(formatted_companies.values())

    def _create_company_entry(self, company, regimen):
        """Crea la entrada de una compañía."""
        return {
            "company_id": str(company.company_id),
            "name": company.name,
            "short_name": company.short_name,
            "long_name": company.long_name,
            "object_status_id": str(company.object_status_id),
            "society": company.society,
            "zip_code": company.zip_code,
            "issuing_company_id": company.issuing_company_id,
            "ri": company.ri,
            "regimen_fiscal_id": str(company.regimen_fiscal_id),
            "regimenfiscal_sat": self._safe_get_attribute(regimen, "regimenfiscal_sat"),
            "regimenfiscal_short_name": self._safe_get_attribute(regimen, "short_name"),
            "regimenfiscal_name": self._safe_get_attribute(regimen, "name"),
            "regimenfiscal_long_name": self._safe_get_attribute(regimen, "long_name"),
            "regimen_object_status_id": (
                str(self._safe_get_attribute(regimen, "object_status_id")) if regimen else None
            ),
            "series": [],
        }

    def _create_series_entry(self, series):
        """Crea la entrada de una serie."""
        return {
            "cat_serie_id": str(series.cat_serie_id),
            "name": series.name,
            "short_name": series.short_name,
            "long_name": series.long_name,
            "is_electronic": bool(series.is_electronic),
            "status": str(series.object_status_id),
        }

    def _safe_get_attribute(self, obj, attr):
        """Obtiene un atributo de forma segura (equivalente a la función rget original)."""
        return getattr(obj, attr) if obj is not None else None

    def company_product_subsidiary(
        self, company_id: Optional[str] = None, subsidiary_id: Optional[str] = None
    ):
        if not company_id or not subsidiary_id:
            return []
        query = (
            select(Products)
            .where(
                (SubsidiaryCompanies.company_id == company_id)
                & (SubsidiaryCompanies.subsidiary_id == subsidiary_id)
            )
        )
        results = self.session_manager.session.exec(query).all()
        return [
            {
                "product_id": product.product_id,
                "name": product.name,
                "short_name": product.short_name,
                "long_name": product.long_name,
                "created_at": (
                    product.created_at.isoformat() if product.created_at else None
                ),
                "updated_at": (
                    product.updated_at.isoformat() if product.updated_at else None
                ),
            }
            for product in results
        ]

    def search_companies(
        self,
        search_companies: Optional[str] = None,
        order_by: str = "name",
    ) -> List[dict]:
        order_field = getattr(Company, order_by, Company.name)
        if not search_companies:
            query = (
                select(
                    Company.company_id,
                    Company.name,
                    Company.short_name,
                    Company.long_name,
                    Company.object_status_id,
                    Company.created_by,
                    Company.updated_by,
                    Company.society,
                    Company.zip_code,
                    Company.issuing_company_id,
                    Company.ri,
                    Company.regimen_fiscal_id,
                    CatRegimenfiscalSat.regimenfiscal_sat.label("regimenfiscal_sat"),
                    CatRegimenfiscalSat.short_name.label("regimenfiscal_short_name"),
                    CatRegimenfiscalSat.name.label("regimenfiscal_name"),
                    CatRegimenfiscalSat.long_name.label("regimenfiscal_long_name"),
                )
                .join(
                    CatRegimenfiscalSat,
                    Company.regimen_fiscal_id
                    == CatRegimenfiscalSat.cat_regimenfiscal_sat_id,
                )
                .order_by(order_field)
            )
            results = self.session_manager.session.exec(query).all()
            formatted_results = []
            for company in results:
                formatted_results.append(
                    {
                        "company_id": str(company.company_id),
                        "name": company.name,
                        "short_name": company.short_name,
                        "long_name": company.long_name,
                        "object_status_id": str(company.object_status_id),
                        "created_by": company.created_by,
                        "updated_by": company.updated_by,
                        "society": company.society,
                        "zip_code": company.zip_code,
                        "issuing_company_id": company.issuing_company_id,
                        "ri": company.ri,
                        "cat_regimenfiscal_sat_id": str(
                            company.regimen_fiscal_id
                        ),
                        "regimenfiscal_sat": company.regimenfiscal_sat,
                        "regimenfiscal_short_name": company.regimenfiscal_short_name,
                        "regimenfiscal_name": company.regimenfiscal_name,
                        "regimenfiscal_long_name": company.regimenfiscal_long_name,
                    }
                )

            return formatted_results

        search_pattern = f"%{search_companies.upper()}%"
        query = (
            select(
                Company.company_id,
                Company.name,
                Company.short_name,
                Company.long_name,
                Company.object_status_id,
                Company.created_by,
                Company.updated_by,
                Company.society,
                Company.zip_code,
                Company.issuing_company_id,
                Company.ri,
                Company.regimen_fiscal_id,
                CatRegimenfiscalSat.regimenfiscal_sat.label("regimenfiscal_sat"),
                CatRegimenfiscalSat.short_name.label("regimenfiscal_short_name"),
                CatRegimenfiscalSat.name.label("regimenfiscal_name"),
                CatRegimenfiscalSat.long_name.label("regimenfiscal_long_name"),
            )
            .join(
                CatRegimenfiscalSat,
                Company.regimen_fiscal_id
                == CatRegimenfiscalSat.cat_regimenfiscal_sat_id,
            )
            .where(
                or_(
                    func.upper(Company.name).like(search_pattern),
                    func.upper(Company.short_name).like(search_pattern),
                    func.upper(Company.ri).like(search_pattern),
                    func.upper(CatRegimenfiscalSat.regimenfiscal_sat).like(
                        search_pattern
                    ),
                    func.upper(CatRegimenfiscalSat.name).like(search_pattern),
                    func.upper(CatRegimenfiscalSat.long_name).like(search_pattern),
                )
            )
            .order_by(order_field)
        )

        results = self.session_manager.session.exec(query).all()

        formatted_results = []
        for company in results:
            formatted_results.append(
                {
                    "company_id": str(company.company_id),
                    "name": company.name,
                    "short_name": company.short_name,
                    "long_name": company.long_name,
                    "object_status_id": str(company.object_status_id),
                    "created_by": company.created_by,
                    "updated_by": company.updated_by,
                    "society": company.society,
                    "zip_code": company.zip_code,
                    "issuing_company_id": company.issuing_company_id,
                    "ri": company.ri,
                    "cat_regimenfiscal_sat_id": str(company.regimen_fiscal_id),
                    "regimenfiscal_sat": company.regimenfiscal_sat,
                    "regimenfiscal_short_name": company.regimenfiscal_short_name,
                    "regimenfiscal_name": company.regimenfiscal_name,
                    "regimenfiscal_long_name": company.regimenfiscal_long_name,
                }
            )

        return formatted_results

    def list_company_with_search(self, filters: Optional[FilterCompanySeries] = None) -> list[dict]:
        statement = select(
            Company.company_id, Company.ri, Company.zip_code, CatRegimenfiscalSat.cat_regimenfiscal_sat_id, Company.issuing_company_id,
            func.coalesce(SubsidiaryCompanies.society, Company.society).label("society"),
            CatRegimenfiscalSat.regimenfiscal_sat, Company.name, Company.object_status_id).distinct().join(SubsidiaryCompanies, Company.company_id == SubsidiaryCompanies.company_id
            ).join(CatRegimenfiscalSat, CatRegimenfiscalSat.cat_regimenfiscal_sat_id == Company.regimen_fiscal_id
            ).where(SubsidiaryCompanies.subsidiary_id == filters.subsidiary_id)

        if filters.search_companies:
            search_pattern = f"%{filters.search_companies.upper()}%"
            statement = statement.where(Company.name.ilike(search_pattern))

        if filters.object_status_id:
            statement = statement.where(Company.object_status_id == filters.object_status_id)
        
        return [item._asdict() for item in self.session_manager.session.exec(statement).all()]
    
    def get_series_by_company(self, filters: FilterCompanySeries):
        if not filters.cat_document_type_id:
            raise ValueError("cat_document_type_id is required")

        query = select(CatSeries).where(
            (CatSeries.company_id == filters.company_id) &
            (CatSeries.cat_document_type_id == filters.cat_document_type_id)
        )

        if filters.is_electronic is not None:
            query = query.where(CatSeries.is_electronic == filters.is_electronic)

        if filters.object_status_id:
            query = query.where(CatSeries.object_status_id == filters.object_status_id)
        
        series = self.session_manager.session.exec(query).all()
        return [
            {
                "cat_serie_id": s.cat_serie_id,
                "name": s.name,
                "short_name": s.short_name,
                "long_name": s.long_name,
                "sender_address_id": s.sender_address_id,
                "is_electronic": s.is_electronic,
                "object_status_id": str(s.object_status_id)
            }
            for s in series
        ]
    
    def get_company_issuing_company_id(self, company_id):
        query = select(Company.issuing_company_id).where(Company.company_id == company_id)
        return self.session_manager.session.exec(query).one()

    def company_add(self, company: Company):
        self.session_manager.session.add(company)
        self.session_manager.session.flush()

    def company_update(self, company: Company):
        query = update(Company).where(Company.company_id == company.company_id).values(
            name=company.name,
            short_name=company.short_name,
            long_name=company.long_name,
            object_status_id=company.object_status_id,
            group_id = company.group_id,
            society=company.society,
            zip_code=company.zip_code,
            issuing_company_id=company.issuing_company_id,
            ri=company.ri,
            regimen_fiscal_id=company.regimen_fiscal_id,
            cat_business_line_id = company.cat_business_line_id,
            updated_by = company.updated_by,
            updated_at = company.updated_at
        )
        self.session_manager.session.exec(query)
        self.session_manager.session.flush()
    
    def subsidiary_company_add(self, subsidiary_company: SubsidiaryCompanies):
        self.session_manager.session.add(subsidiary_company)
        self.session_manager.session.flush()

    def subsidiary_company_update(self, subsidiary_company: SubsidiaryCompanies):
        query = update(SubsidiaryCompanies).where(SubsidiaryCompanies.subsidiary_company_id == subsidiary_company.subsidiary_company_id
            ).values(
            subsidiary_id = subsidiary_company.subsidiary_id,
            company_id = subsidiary_company.company_id,
            object_status_id = subsidiary_company.object_status_id,
            society = subsidiary_company.society,
            updated_by = subsidiary_company.updated_by,
            updated_at = subsidiary_company.updated_at
        )
        self.session_manager.session.exec(query)
        self.session_manager.session.flush()

    def subsidiary_company_business_add(self, subsidiary_company_business: SubsidiaryCompanyBusiness):
        self.session_manager.session.add(subsidiary_company_business)
        self.session_manager.session.flush()
    
    def subsidiary_company_business_update(self, subsidiary_company_business: SubsidiaryCompanyBusiness):
        query = update(SubsidiaryCompanyBusiness).where(
            SubsidiaryCompanyBusiness.subsidiary_company_business_id == subsidiary_company_business.subsidiary_company_business_id
            ).values(
            subsidiary_company_id = subsidiary_company_business.subsidiary_company_id,
            business_area_id = subsidiary_company_business.business_area_id,
            object_status_id = subsidiary_company_business.object_status_id,
            updated_by = subsidiary_company_business.updated_by,
            updated_at = subsidiary_company_business.updated_at
        )
        self.session_manager.session.exec(query)
        self.session_manager.session.flush()
    
    def company_names_add(self, company_names: CompanyNames):
        self.session_manager.session.add(company_names)
        self.session_manager.session.flush()

    def company_names_update(self, company_names: CompanyNames):
        query = update(CompanyNames).where(CompanyNames.company_name_id == company_names.company_id).values(
            name = company_names.name,
            short_name = company_names.short_name,
            long_name = company_names.long_name,
            company_id = company_names.company_id,
            object_status_id = company_names.object_status_id,
            rfc = company_names.rfc,
            updated_by = company_names.updated_by,
            updated_at = company_names.updated_at
        )
        self.session_manager.session.exec(query)
        self.session_manager.session.flush()
    
    def company_names_regimen_add(self, company_names_regimen: CompanyNamesRegimen):
        self.session_manager.session.add(company_names_regimen)
        self.session_manager.session.flush()

    def company_names_regimen_update(self, company_names_regimen: CompanyNamesRegimen):
        query = update(CompanyNamesRegimen).where(
            CompanyNamesRegimen.company_name_regimen_id == company_names_regimen.company_name_regimen_id
            ).values(
            company_name_id = company_names_regimen.company_name_id,
            cat_regimenfiscal_sat_id = company_names_regimen.cat_regimenfiscal_sat_id,
            object_status_id = company_names_regimen.object_status_id,
            updated_by = company_names_regimen.updated_by,
            updated_at = company_names_regimen.updated_at
        )
        self.session_manager.session.exec(query)
        self.session_manager.session.flush()
    
    def query(self, query):
        self.session_manager.session.exec(query)
        self.session_manager.session.flush()
        
    def list(self, query):
        response = self.session_manager.session.exec(query)
        return response.all()
    
    def get_company_by_invoice_batch(self, filter):
        query = (
            select(
                Company.company_id,
                Company.name.label("company_name"),
                Company.ri,
                BusinessAreas.name.label("business_name"),
                BusinessAreas.short_name.label("business_short_name"),
                BusinessAreas.business_area_id,
                BusinessAreas.cat_business_area_type_id,
                CatSeries.name.label("series_name"),
                CatSeries.short_name.label("series_short_name"),
                CatSeries.cat_serie_id,
                Company.zip_code,
                CatRegimenfiscalSat.regimenfiscal_sat,
                CatSeries.sender_address_id
            )
            .join(SubsidiaryCompanies, SubsidiaryCompanies.company_id == Company.company_id, isouter=True)
            .join(
                SubsidiaryCompanyBusiness, 
                and_(
                    SubsidiaryCompanyBusiness.subsidiary_company_id == SubsidiaryCompanies.subsidiary_company_id, 
                    SubsidiaryCompanyBusiness.object_status_id == Generico.ACTIVO.value
                ), isouter=True
            )
            .join(
                BusinessAreas, 
                and_(
                    BusinessAreas.business_area_id == SubsidiaryCompanyBusiness.business_area_id, 
                    BusinessAreas.object_status_id == Generico.ACTIVO.value
                ), isouter=True
            )
            .join(
                CatSeries,
                and_(
                    CatSeries.company_id == Company.company_id,
                    SubsidiaryCompanies.subsidiary_id == CatSeries.subsidiary_id,
                    CatSeries.cat_document_type_id == DocumentTypes.FACTURA.value,
                    CatSeries.is_electronic,
                    CatSeries.object_status_id == Generico.ACTIVO.value
                ),
                isouter=True
            )
            .join(CatRegimenfiscalSat, CatRegimenfiscalSat.cat_regimenfiscal_sat_id == Company.regimen_fiscal_id, isouter=True)
            .where(SubsidiaryCompanies.subsidiary_id == Subsidiaries.NACIONAL.value, Company.object_status_id == Generico.ACTIVO.value)
        )
        if filter.ri:
            query = query.where(Company.ri.cast(Integer) == int(filter.ri))
        
        if filter.short_name:
            query = query.where(or_(BusinessAreas.short_name == filter.short_name, BusinessAreas.name == filter.short_name))

        if filter.cat_series:
            query = query.where(CatSeries.short_name == filter.cat_series)
        else:
            results = self.session_manager.session.exec(query).all()
            if len(results) > 1:
                return "La compañia y área de negocio tienen más de una serie asignada, "

        results = self.session_manager.session.exec(query).first()
        
        if not results:
            logger.info("No se encontro compania.")
            return results

        formatted_companies = {
            "company_id": results[0],
            "company_name": str(results[1]),
            "ri": str(results[2]),
            "business_name": str(results[3]),
            "business_short_name": str(results[4]),
            "business_area_id": results[5],
            "cat_business_area_type_id": results[6],
            "series_name": str(results[7]),
            "series_short_name": results[8],
            "cat_serie_id": str(results[9]),
            "zip_code": str(results[10]),
            "regimen_fiscal": str(results[11]),
            "sender_address_id": str(results[12]) if results[12] else ""
        }

        return formatted_companies

    def find_by_id(self, company_id: str):
        query = select(Company).where(Company.company_id == company_id)
        result = self.session_manager.session.exec(query).first()
        return result

    def find_by_rfc(self, rfc):   
        if isinstance(self.session_manager, SessionManager):
            session_manager = self.session_manager.session
        else:
            session_manager = self.session_manager

        query = (select(Company)
                 .join(CompanyNames, 
                       and_(CompanyNames.company_id ==  Company.company_id, 
                            CompanyNames.object_status_id == Generico.ACTIVO.value))
                 .where(and_(Company.object_status_id == Generico.ACTIVO.value,
                             CompanyNames.rfc == rfc.upper())
                        )
                )
        
        results = session_manager.exec(query).one_or_none()
        return results