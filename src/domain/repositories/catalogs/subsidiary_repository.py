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

from domain.entity_config import MODEL_MAP


class SubsidiaryRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def listSubsidiaries(self, subsidiaries: list):
        results = {}

        for subsidiary in subsidiaries['filter']:
            model_class_name = subsidiary['model_class']
            status = subsidiary['status']

            model_class = MODEL_MAP.get(model_class_name)

            if model_class:
                query = select(model_class).where(model_class.object_status_id == status)
                intances = self.session_manager.session.exec(query).all()
                results[model_class_name] = [instance.model_dump() for instance in intances]

        return results