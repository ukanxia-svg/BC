from domain.entities.companies.company import Company
from domain.entities.companies.products import Products
from domain.entities.companies.company_products import CompanyProducts
from domain.entities.companies.company_product_subsidiary import (
    CompanyProductSubsidiary,
)
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from sqlmodel import select, or_, func
from typing import List, Optional
from datetime import datetime

from domain.utils.constants import Status


class CompanyRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def list_all_companies(self, company_data: Optional[str] = None):
        query = select(
            Company.company_id,
            Company.name,
            Company.short_name,
            Company.long_name,
            Company.object_status_id,
            Company.society,
            Company.zip_code,
            Company.issuing_company_id,
            Company.ri,
            Company.regimen_fiscal_id,
            CatRegimenfiscalSat.regimenfiscal_sat,
            CatRegimenfiscalSat.short_name.label("regimenfiscal_short_name"),
            CatRegimenfiscalSat.name.label("regimenfiscal_name"),
            CatRegimenfiscalSat.long_name.label("regimenfiscal_long_name"),
            CatRegimenfiscalSat.object_status_id.label("regimen_object_status_id"),
        ).join(
            CatRegimenfiscalSat,
            CatRegimenfiscalSat.cat_regimenfiscal_sat_id == Company.regimen_fiscal_id,
        )
        from sqlalchemy.dialects import postgresql

        compiled_stmt = query.compile(
            dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}
        )
        print(str(compiled_stmt))
        if company_data:
            statement = statement.where(Company.name.ilike(f"%{company_data}%"))
        company = self.session_manager.session.exec(query).all()
        return company

    def company_product_subsidiary(
        self, company_id: Optional[str] = None, subsidiary_id: Optional[str] = None
    ):
        if not company_id or not subsidiary_id:
            return []
        query = (
            select(Products)
            .join(CompanyProducts, CompanyProducts.product_id == Products.product_id)
            .join(
                CompanyProductSubsidiary,
                CompanyProductSubsidiary.company_product_id
                == CompanyProducts.company_product_id,
            )
            .where(
                (CompanyProducts.company_id == company_id)
                & (CompanyProductSubsidiary.subsidiary_id == subsidiary_id)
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
        limit: int = 5,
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
                    Company.cat_regimenfiscal_sat_id,
                    CatRegimenfiscalSat.regimenfiscal_sat.label("regimenfiscal_sat"),
                    CatRegimenfiscalSat.short_name.label("regimenfiscal_short_name"),
                    CatRegimenfiscalSat.name.label("regimenfiscal_name"),
                    CatRegimenfiscalSat.long_name.label("regimenfiscal_long_name"),
                )
                .join(
                    CatRegimenfiscalSat,
                    Company.cat_regimenfiscal_sat_id
                    == CatRegimenfiscalSat.cat_regimenfiscal_sat_id,
                )
                .order_by(order_field)
                .limit(limit)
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
                            company.cat_regimenfiscal_sat_id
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
                Company.cat_regimenfiscal_sat_id,
                CatRegimenfiscalSat.regimenfiscal_sat.label("regimenfiscal_sat"),
                CatRegimenfiscalSat.short_name.label("regimenfiscal_short_name"),
                CatRegimenfiscalSat.name.label("regimenfiscal_name"),
                CatRegimenfiscalSat.long_name.label("regimenfiscal_long_name"),
            )
            .join(
                CatRegimenfiscalSat,
                Company.cat_regimenfiscal_sat_id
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
            .limit(limit)
        )

        results = self.session_manager.session.exec(query).all()

        formatted_results = []
        print(company, "company")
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
                    "cat_regimenfiscal_sat_id": str(company.cat_regimenfiscal_sat_id),
                    "regimenfiscal_sat": company.regimenfiscal_sat,
                    "regimenfiscal_short_name": company.regimenfiscal_short_name,
                    "regimenfiscal_name": company.regimenfiscal_name,
                    "regimenfiscal_long_name": company.regimenfiscal_long_name,
                }
            )

        return formatted_results

    def list_company_with_search(self, search_companies: Optional[str] = None) -> list[dict]:
        query = (
                    select(
                        Company.company_id,
                        Company.name,
                    )
                    .where(Company.object_status_id == Status.ACTIVO.value)
                    .order_by(Company.name.asc())
                    .limit(5)
                )

        if search_companies:
            search_pattern = f"%{search_companies.upper()}%"
            query = query.where(Company.name.ilike(search_pattern))

        results = self.session_manager.session.exec(query).all()

        formatted_results = [
            {
                "company_id": str(company.company_id),
                "name": company.name,
            }
            for company in results
        ]

        return formatted_results
