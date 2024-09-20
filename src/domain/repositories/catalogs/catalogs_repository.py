from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.subsidiary_invoice_types import SubsidiaryInvoiceTypes
from sqlmodel import select, or_, func
from typing import List, Optional
from datetime import datetime

from domain.entity_config import MODEL_MAP
# from domain.utils.constants import Status


class CatalogsRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def listCatalogs(self, catalogs: list):
        results = {}

        for catalog in catalogs['filter']:
            model_class_name = catalog['model_class']
            status = catalog['status']

            model_class = MODEL_MAP.get(model_class_name)

            if model_class:
                if model_class_name == "SubsidiaryInvoiceTypes":
                    query = (
                        select(SubsidiaryInvoiceTypes, CatInvoicingTypes)
                        .join(CatInvoicingTypes, SubsidiaryInvoiceTypes.cat_invoice_type_id == CatInvoicingTypes.cat_invoice_type_id)
                        .where(SubsidiaryInvoiceTypes.object_status_id == status)
                    )
                    
                    instances = self.session_manager.session.exec(query).all()
                    results[model_class_name] = [
                        {
                            "subsidiary_id": subsidiary.subsidiary_id,
                            "object_status_id": subsidiary.object_status_id,
                            "cat_invoice_type_id": subsidiary.cat_invoice_type_id,
                            "subsidiary_invoice_type_id": subsidiary.subsidiary_invoice_type_id,
                            "long_name": cat_invoice.long_name  
                        }
                        for subsidiary, cat_invoice in instances]
                else:
                    query = select(model_class).where(model_class.object_status_id == status)
                    instances = self.session_manager.session.exec(query).all()
                    results[model_class_name] = [instance.model_dump() for instance in instances]

        return results