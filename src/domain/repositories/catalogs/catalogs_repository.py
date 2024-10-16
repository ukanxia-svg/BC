from domain.entities.catalogs.cat_claveunidad_sat import CatClaveunidadSat
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.invoice.subsidiary_invoice_types import SubsidiaryInvoiceTypes
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_invoice_operation_class import CatInvoiceOperationClass

from sqlmodel import select, or_, func
from typing import List, Optional
from datetime import datetime

from domain.entity_config import MODEL_MAP
from domain.utils.status_enums import Generico


class CatalogsRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def listCatalogs(self, catalogs: list):
        results = {}

        for catalog in catalogs['filter']:
            model_class_name = catalog['model_class']
            status = catalog['status']
            subsidiary_id = catalog.get('subsidiary_id', None)
            cat_invoice_type_id = catalog.get('cat_invoice_type_id', None)
            cat_invoice_subcategory_id = catalog.get('cat_invoice_subcategory_id', None)
            model_class = MODEL_MAP.get(model_class_name)
            if model_class:
                query = select(model_class)

                if 'SubsidiaryTaxes' in model_class_name:
                    query = select(CatTaxes).join(model_class, model_class.cat_tax_id == CatTaxes.cat_tax_id)
                
                if 'CatClaveunidadSubsidiary' in model_class_name:
                    query = select(CatClaveunidadSat).join(model_class, model_class.cat_clave_unidad_sat_id == CatClaveunidadSat.cat_claveunidad_sat_id)

                if status: 
                    query = query.where(model_class.object_status_id == status)

                if subsidiary_id:
                    query = query.where(model_class.subsidiary_id == subsidiary_id)

                instances = self.session_manager.session.exec(query).all()

                if "CatInvoiceSubTypes" in model_class_name and cat_invoice_type_id:
                    query = select(CatInvoiceSubTypes).where(
                        CatInvoiceSubTypes.cat_invoice_type_id == cat_invoice_type_id
                    )

                    instances = self.session_manager.session.exec(query).all()
                    results[model_class_name] = [instance.model_dump() for instance in instances]
                    print('\n\n\n RESULTS CatInvoiceSubTypes \n\n\n', results)
                    
                if "CatInvoiceOperationClass" in model_class_name and cat_invoice_subcategory_id:
                    query = select(CatInvoiceOperationClass).where(
                        CatInvoiceOperationClass.cat_invoice_subcategory_id == cat_invoice_subcategory_id
                    )

                    instances = self.session_manager.session.exec(query).all()
                    results[model_class_name] = [instance.model_dump() for instance in instances]
                    print('\n\n\n RESULTS CatInvoiceOperationClass \n\n\n', results)


                if "SubsidiaryInvoiceTypes" in model_class_name:
                    query = (
                        select(SubsidiaryInvoiceTypes, CatInvoicingTypes)
                        .join(CatInvoicingTypes, SubsidiaryInvoiceTypes.cat_invoice_type_id == CatInvoicingTypes.cat_invoice_type_id)
                        .where(SubsidiaryInvoiceTypes.object_status_id == status)
                        .where(SubsidiaryInvoiceTypes.subsidiary_id == subsidiary_id)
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
                
                if model_class_name not in results:
                    query = select(model_class).where(model_class.object_status_id == status)
                    instances = self.session_manager.session.exec(query).all()
                    results[model_class_name] = [instance.model_dump() for instance in instances]

        return results