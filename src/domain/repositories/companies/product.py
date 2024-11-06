from sqlalchemy import MetaData, update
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

    def product_update(self, product: Products):
        query = update(Products).where(Products.product_id == product.product_id).values(
                name = product.name,
                short_name = product.short_name,
                long_name = product.long_name,
                object_status_id = product.object_status_id,
                cat_product_type_id = product.cat_product_type_id,
                air_on = product.air_on,
                updated_by = product.updated_by,
                updated_at = product.updated_at                
            )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()

    