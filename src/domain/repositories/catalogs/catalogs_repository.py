from domain.entities.base_entity import ModelBase
from domain.entities.catalogs.cat_clave_unidad_subsidiary import CatClaveunidadSubsidiary
from domain.entities.catalogs.cat_claveunidad_sat import CatClaveunidadSat
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.subsidiary_taxes import SubsidiaryTaxes
from domain.entities.invoice.subsidiary_invoice_types import SubsidiaryInvoiceTypes
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_invoice_operation_class import CatInvoiceOperationClass

from sqlmodel import Session, select, or_, func, literal
from typing import List, Optional
from datetime import datetime

from domain.entity_config import MODEL_MAP


class CatalogsRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def listCatalogs(self, catalogs: list):
        """
        Obtiene una lista de catálogos especificados, excluyendo relaciones y campos de ModelBase.
        """
        results = {}
        for catalog in catalogs['filter']:
            model_class_name = catalog['model_class']
            status = catalog['status']
            subsidiary_id = catalog.get('subsidiary_id', None)
            limit = catalog.get('limit', None)
            searchName = catalog.get('searchName', None)
            cat_invoice_type_id = catalog.get('cat_invoice_type_id', None)
            cat_invoice_subcategory_id = catalog.get('cat_invoice_subcategory_id', None)
            model_class = MODEL_MAP.get(model_class_name)
            if model_class:
                query = select(model_class)

                if 'CatTaxes' in model_class_name:
                    query = select(model_class).join(SubsidiaryTaxes, model_class.cat_tax_id == SubsidiaryTaxes.cat_tax_id).where(SubsidiaryTaxes.subsidiary_id == subsidiary_id)
                
                if 'CatClaveunidadSat' in model_class_name:
                    query = select(model_class).join(CatClaveunidadSubsidiary, model_class.cat_claveunidad_sat_id == CatClaveunidadSubsidiary.cat_clave_unidad_sat_id).where(CatClaveunidadSubsidiary.subsidiary_id == subsidiary_id)

                if model_class_name == "CatInvoicingTypes":
                    query = select(model_class).join(SubsidiaryInvoiceTypes, model_class.cat_invoice_type_id == SubsidiaryInvoiceTypes.cat_invoice_type_id).where(SubsidiaryInvoiceTypes.subsidiary_id == subsidiary_id)

                if model_class_name == "CatInvoiceSubTypes" and cat_invoice_type_id:
                    query = select(CatInvoiceSubTypes).where(CatInvoiceSubTypes.cat_invoice_type_id == cat_invoice_type_id)

                if model_class_name == "CatInvoiceOperationClass":
                    query = select(CatInvoiceOperationClass).where(CatInvoiceOperationClass.cat_invoice_subcategory_id == cat_invoice_subcategory_id)
                
                # Filtrar por status y subsidiary_id
                if status: 
                    query = query.where(model_class.object_status_id == status)

                 # Aplicar limit si existe
                if limit:
                    query = query.limit(int(limit))

                # aplicar ordenamiento ascendente
                if model_class_name == 'CatSansaDestinities':
                    query = query.order_by(model_class.destiny_name.asc())
                elif model_class_name == 'CatClaveunidadSat':
                    query = query.order_by(model_class.description.asc())
                elif model_class_name == 'CatProductosServiciosSat':
                    query = query.order_by(model_class.descripcion.asc())
                else:
                    query = query.order_by(model_class.name.asc())

                # Aplicar busqueda por name
                if searchName:
                    if model_class_name == 'CatSansaDestinities':
                        search_conditions = ( 
                            model_class.destiny_name.ilike(f"%{searchName}%")
                            | model_class.destiny_code.ilike(f"%{searchName}%")
                            )
                    else:
                        search_conditions = or_(
                            model_class.long_name.ilike(f"%{searchName}%") if hasattr(model_class, 'long_name') else literal(False),
                            model_class.short_name.ilike(f"%{searchName}%") if hasattr(model_class, 'short_name') else literal(False),
                            model_class.name.ilike(f"%{searchName}%")
                            )
                        
                    query = query.where(search_conditions)

                # exec query
                instances = self.session_manager.session.exec(query).all()
                
                # Excluir relaciones y campos de ModelBase
                results[model_class_name] = [
                    {key: value for key, value in instance.model_dump().items() 
                    if key not in ModelBase.__fields__ and not isinstance(value, (Session, list))} 
                    for instance in instances]

        return results
    

    def listClassificationCatalogs(self, catalogs: list):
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

                if model_class_name == "CatInvoiceSubTypes":
                    query = select(CatInvoiceSubTypes).where(
                        CatInvoiceSubTypes.cat_invoice_type_id == cat_invoice_type_id
                    )
                    instances = self.session_manager.session.exec(query).all()
                    results[model_class_name] = [instance.model_dump() for instance in instances]
                
                if model_class_name == "CatInvoiceOperationClass":
                    query = select(CatInvoiceOperationClass).where(
                        CatInvoiceOperationClass.cat_invoice_subcategory_id == cat_invoice_subcategory_id
                    )
                    instances = self.session_manager.session.exec(query).all()
                    results[model_class_name] = [instance.model_dump() for instance in instances]

                if model_class_name == "SubsidiaryInvoiceTypes":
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