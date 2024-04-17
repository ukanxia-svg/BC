from domain.entities.companies.company import Company
from domain.entities.companies.products import Products
from domain.entities.companies.company_products import CompanyProducts
from domain.entities.companies.company_product_subsidiary import CompanyProductSubsidiary
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from sqlmodel import select
from typing import List, Optional
from datetime import datetime

class CompaniRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def company_product_subsidiary (self, company_id: Optional[str] = None, subsidiary_id: Optional[str] = None):
        if not company_id or not subsidiary_id:
            return []
        query = (
            select(Products)
            .join(CompanyProducts, CompanyProducts.product_id == Products.product_id)
            .join(CompanyProductSubsidiary, CompanyProductSubsidiary.company_product_id == CompanyProducts.company_product_id)
            .where(
                (CompanyProducts.company_id == company_id) &
                (CompanyProductSubsidiary.subsidiary_id == subsidiary_id)
            )
        )
        results = self.session_manager.session.exec(query).all()
        return [{
            "product_id": product.product_id,
            "name": product.name,
            "short_name": product.short_name,
            "long_name": product.long_name,
            "created_at": product.created_at.isoformat() if product.created_at else None,
            "updated_at": product.updated_at.isoformat() if product.updated_at else None
        } for product in results]