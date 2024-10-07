from typing import List
from domain.entities.catalogs.cat_object import CatObjects
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.companies.company_product_subsidiary import CompanyProductSubsidiary
from domain.entities.companies.subsidiary import Subsidiaries, SubsidiaryAdress
from domain.repositories.base_repository import BaseRepository
from sqlalchemy import MetaData, select, update
from domain.utils.status_enums import Generico


class SubsidiariesRepository(BaseRepository):
    def __init__(self, model, session):
        super().__init__(model, session)
        self.metadata = MetaData()
        self.session_manager = session

    def subsidiary_add(self,subsidiary: Subsidiaries):
        self.session_manager.session.add(subsidiary)
        self.session_manager.session.flush()

    def subsidiary_update(self, subsidiary: Subsidiaries):
        query = update(Subsidiaries).where(Subsidiaries.subsidiary_id == subsidiary.subsidiary_id).values(
            name=subsidiary.name,
            short_name=subsidiary.short_name,
            long_name=subsidiary.long_name,
            object_status_id=subsidiary.object_status_id,
            subsidiary_type_id=subsidiary.subsidiary_type_id,
            zip_code=subsidiary.zip_code,
            const_centre=subsidiary.const_centre,
            updated_by = subsidiary.updated_by,
            updated_at = subsidiary.updated_at
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()

    def subsiadiary_add_product(self, subsidiary: Subsidiaries, product: CompanyProductSubsidiary):
        product.subsidiary_id = subsidiary.subsidiary_id
        self.session_manager.session.add(product)
        self.session_manager.session.flush()

    def subsidiary_product_update(self, subsidiary_id: str, products: List[CompanyProductSubsidiary]):
        query = select(CompanyProductSubsidiary).where(CompanyProductSubsidiary.subsidiary_id == subsidiary_id)
        original_products = self.session_manager.session.execute(query).scalars().all()
        original_ids = [str(product.company_product_id) for product in original_products]
        incoming_ids = [str(product.company_product_id) for product in products]

        update_products = [product for product in original_products if str(product.company_product_id) in incoming_ids]
        new_products = [product for product in products if str(product.company_product_id) not in original_ids]
        deactivated_products = [product for product in original_products if str(product.company_product_id) not in incoming_ids]

        for product in update_products:
            query = update(CompanyProductSubsidiary).where(CompanyProductSubsidiary.company_product_id == product.company_product_id).values(
                company_product_subsidiary_id=product.company_product_subsidiary_id,
                company_product_id=product.company_product_id,
                subsidiary_id=subsidiary_id,
                society=product.society
            )
            self.session_manager.session.execute(query)
            self.session_manager.session.flush()
        
        for product in deactivated_products:
            query = update(CompanyProductSubsidiary).where(CompanyProductSubsidiary.company_product_id == product.company_product_id).values(
                object_status_id=Generico.INACTIVO.value
            )
            self.session_manager.session.execute(query)
            self.session_manager.session.flush()
        
        for product in new_products:
            product.subsidiary_id = subsidiary_id
            self.session_manager.session.add(product)
            self.session_manager.session.flush()

    def get_subsidiary_zip_code(self,subsidiary_id):
        statement = select(Subsidiaries.zip_code).where(Subsidiaries.subsidiary_id == subsidiary_id)
        result = self.session_manager.session.execute(statement).first()
        return result[0]
        
    def subsidiary_address_add(self,subsidiary_address: SubsidiaryAdress):
            self.session_manager.session.add(subsidiary_address)
            self.session_manager.session.flush()

    def subsidiary_address_update(self, subsidiary_address: SubsidiaryAdress):
        query = update(SubsidiaryAdress).where(SubsidiaryAdress.subsidiary_address_id == subsidiary_address.subsidiary_address_id).values(
            name = subsidiary_address.name,
            short_name = subsidiary_address.short_name,
            long_name = subsidiary_address.long_name,
            subsidiary_id = subsidiary_address.subsidiary_id,
            object_status_id = subsidiary_address.object_status_id,
            updated_by = subsidiary_address.updated_by,
            updated_at = subsidiary_address.updated_at
        )
        self.session_manager.session.execute(query)
        self.session_manager.session.flush()

            