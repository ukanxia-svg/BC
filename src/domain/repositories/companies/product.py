from typing import List
from sqlalchemy import MetaData, select, update
from domain.entities.catalogs.cat_object import CatObjects
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.companies.company_products import CompanyProducts
from domain.entities.companies.products import Products
from domain.repositories.base_repository import BaseRepository


class ProductsRepository(BaseRepository):
    def __init__(self, model, session):
        super().__init__(model, session)
        self.metadata = MetaData()
        self.session_manager = session

    def product_add(self, product: Products):
        self.session_manager.session.add(product)
        self.session_manager.session.flush()
    
    def company_products_add(self, company_product: CompanyProducts):
        self.session_manager.session.add(company_product)
        self.session_manager.session.flush()

    def product_update(self, product: Products):
        query = update(Products).where(Products.product_id == product.product_id).values(
                name=product.name,
                short_name=product.short_name,
                long_name=product.long_name,
                object_status_id=product.object_status_id,
                air_on=product.air_on,
            )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()

    def company_products_update(self, product_id: str, company_products: List[dict]):
        query = select(CompanyProducts).where(CompanyProducts.product_id == product_id)
        original_company_products = self.session_manager.session.execute(query).scalars().all()
        original_ids = [str(company_product.company_product_id) for company_product in original_company_products]
        incoming_ids = [str(company_product["company_product_id"]) for company_product in company_products]

        update_company_products = [company_product for company_product in original_company_products if str(company_product.company_product_id) in incoming_ids]
        new_company_products = [CompanyProducts(**company_product) for company_product in company_products if company_product["company_product_id"] not in original_ids]
        deactivated_company_products = [company_product for company_product in original_company_products if str(company_product.company_product_id) not in incoming_ids]

        for company_product in update_company_products:
            query = update(CompanyProducts).where(CompanyProducts.company_product_id == company_product.company_product_id).values(
                company_id=company_product.company_id,
                product_id=product_id,
            )
            self.session_manager.session.execute(query)
            self.session_manager.session.flush()
            
        query = (
            select(ObjectStatus)
            .join(
                CatObjects, CatObjects.cat_object_id == ObjectStatus.cat_object_id
            )
            .join(CatStatus, CatStatus.cat_status_id == ObjectStatus.cat_status_id)
            .where(CatObjects.name == 'GENERICO')
            .where(CatStatus.name == 'INACTIVO')
            .order_by(CatObjects.cat_object_id)
        )
        generic_inactive_status = self.session_manager.session.execute(query).scalar_one()
        for company_product in deactivated_company_products:
            query = update(CompanyProducts).where(CompanyProducts.company_product_id == company_product.company_product_id).values(
                object_status_id=generic_inactive_status.object_status_id
            )
            self.session_manager.session.execute(query)
            self.session_manager.session.flush()
        
        for company_product in new_company_products:
            company_product.product_id = product_id
            self.company_products_add(company_product)