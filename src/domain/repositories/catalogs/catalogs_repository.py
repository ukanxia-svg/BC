from domain.entities.catalogs.cat_claveunidad_sat import CatClaveunidadSat
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.companies.company import Company
from domain.entities.companies.products import Products
from domain.entities.companies.company_products import CompanyProducts
from domain.entities.companies.company_product_subsidiary import (
    CompanyProductSubsidiary,
)
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes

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

                #  query
                intances = self.session_manager.session.exec(query).all()

                #  model_class 
                if model_class_name == "SubsidiaryInvoiceTypes":
                    
                    subsidiary_invoice_type_details = [(instance.cat_invoice_type_id, instance.subsidiary_id) for instance in intances]
                    cat_invoice_type_ids = [details[0] for details in subsidiary_invoice_type_details]

                    if cat_invoice_type_ids:
                        cat_invoice_types_query = select(CatInvoicingTypes).where(CatInvoicingTypes.cat_invoice_type_id.in_(cat_invoice_type_ids))
                        cat_invoice_types_instances = self.session_manager.session.exec(cat_invoice_types_query).all()

                        cat_invoicing_types_results = []
                        for cat_invoice_type_instance in cat_invoice_types_instances:
                            subsidiary_ids = [details[1] for details in subsidiary_invoice_type_details if details[0] == cat_invoice_type_instance.cat_invoice_type_id]
                            for sub_id in subsidiary_ids:
                                result = cat_invoice_type_instance.model_dump()
                                result['subsidiary_id'] = sub_id
                                cat_invoicing_types_results.append(result)
                        
                        results['CatInvoicingTypes'] = cat_invoicing_types_results
                else:
                    results[model_class_name] = [instance.model_dump() for instance in intances]
                    
        return results