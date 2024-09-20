from sqlalchemy import delete, update
from sqlmodel import func, or_, select, distinct, and_
from typing import List, Optional
import uuid


class CatYearsRepository:
    def __init__(self, model, session_manager) -> None:
        self.model = model
        self.session_manager = session_manager

    def search_years(self) -> List[str]:

        query = (select(distinct(self.model.year)))
        years = self.session_manager.session.exec(query).all()
        return [str(year) for year in years]



# from domain.entities.companies.company import Company
# from domain.entities.companies.products import Products
# from domain.entities.companies.company_products import CompanyProducts
# from domain.entities.companies.company_product_subsidiary import (
#     CompanyProductSubsidiary,
# )
# from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
# from sqlmodel import select, or_, func
# from typing import List, Optional
# from datetime import datetime

# from domain.entity_config import MODEL_MAP
# from domain.utils.constants import Status


# class CatalogsRepository:
#     def __init__(self, session_manager) -> None:
#         self.session_manager = session_manager

#     def listCatalogs(self, catalogs: list):
#         results = {}

#         for catalog in catalogs['filter']:
#             model_class_name = catalog['model_class']
#             status = catalog['status']

#             model_class = MODEL_MAP.get(model_class_name)

#             if model_class:
#                 query = select(model_class).where(model_class.object_status_id == status)
#                 intances = self.session_manager.session.exec(query).all()
#                 results[model_class_name] = [instance.model_dump() for instance in intances]

#         return results