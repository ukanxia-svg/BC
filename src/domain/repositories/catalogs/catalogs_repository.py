from domain.entities.base_entity import ModelBase
from domain.entities.catalogs.cat_clave_unidad_subsidiary import CatClaveunidadSubsidiary
from domain.entities.catalogs.cat_claveunidad_sat import CatClaveunidadSat
from domain.entities.catalogs.cat_productos_servicios_sat import CatProductosServiciosSat
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.subsidiary_taxes import SubsidiaryTaxes
from domain.entities.invoice.subsidiary_invoice_types import SubsidiaryInvoiceTypes
from domain.entities.catalogs.cat_invoice_subcategories import CatInvoiceSubTypes
from domain.entities.catalogs.cat_invoice_operation_class import CatInvoiceOperationClass
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_periodicidad_sat import CatPeriodicidadSat
from domain.entities.catalogs.cat_meses_sat import CatMesesSat
from domain.entities.catalogs.cat_tiporelacion_sat import CatTiporelacionSat

from sqlmodel import Session, select, or_, func, literal, and_
from domain.utils.status_enums import Generico
from typing import List, Optional
from datetime import datetime

from domain.entity_config import MODEL_MAP
from domain.factory.catalog_generic.FilterStrategyFactory import FilterStrategyFactory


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
            limit = catalog.get('limit', None)
            searchName = catalog.get('searchName', None)
            model_class = MODEL_MAP[model_class_name]
            if model_class:
                query = select(model_class)

                # Seleccionar y aplicar la estrategia de filtrado
                filter_strategy = FilterStrategyFactory.get_strategy(model_class_name)
                query = filter_strategy.apply_filters(query, catalog, model_class)

                 # Aplicar límite y ordenamiento
                if limit:
                    query = query.limit(int(limit))

                # Aplicar ordenamiento
                query = self.apply_ordering(query, model_class, model_class_name)

                # Aplicar condiciones de búsqueda si se proporciona `searchName`
                if searchName:
                    search_conditions = self.build_search_conditions(model_class, model_class_name, searchName)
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
    

    def build_search_conditions(self, model_class, model_class_name, searchName):
        """Construye condiciones de búsqueda."""
        if model_class_name == 'CatSansaDestinities':
            return (
                model_class.destiny_name.ilike(f"%{searchName}%") |
                model_class.destiny_code.ilike(f"%{searchName}%")
            )
        else:
            return or_(
                model_class.long_name.ilike(f"%{searchName}%") if hasattr(model_class, 'long_name') else literal(False),
                model_class.short_name.ilike(f"%{searchName}%") if hasattr(model_class, 'short_name') else literal(False),
                model_class.name.ilike(f"%{searchName}%")
            )
        
    def apply_ordering(self, query, model_class, model_class_name):
        """Aplica el ordenamiento ascendente basado en el tipo de catálogo."""
        if model_class_name == 'CatSansaDestinities':
            return query.order_by(model_class.destiny_name.asc())
        elif model_class_name == 'CatClaveunidadSat':
            return query.order_by(model_class.description.asc())
        elif model_class_name == 'CatProductosServiciosSat':
            return query.order_by(model_class.descripcion.asc())
        elif model_class_name == "CatMotivocancelacionSat":
            return query.order_by(model_class.description.asc())
        else:
            return query.order_by(model_class.name.asc())
        
    def get_clave_unidad_data_by_clave_unidad(self, clave_unidad):
        return self.session_manager.session.query(CatClaveunidadSat).filter(CatClaveunidadSat.claveunidad_sat == clave_unidad).first()

    def get_productoServicio_data_by_productoServicio(self, producto_servivio):
        return self.session_manager.session.query(CatProductosServiciosSat).filter(CatProductosServiciosSat.cat_producto_servicio == producto_servivio).first()

    def get_formapago_data_by_formapago_sat(self, forma_pago):
        return self.session_manager.session.query(CatFormaPagoSat).filter(CatFormaPagoSat.formapago_sat == forma_pago).first()
    
    def get_cat_periodicidad_data_by_periodicidad_sat(self, periodicidad):
        return self.session_manager.session.query(CatPeriodicidadSat).filter(CatPeriodicidadSat.periodicidad_sat == periodicidad).first()
    
    def get_cat_meses_data_by_meses_sat(self, meses):
        return self.session_manager.session.query(CatMesesSat).filter(CatMesesSat.meses_sat == meses).first()
    
    def get_tiporelacion_by_tiporelacion_sat(self, tiporelacion):
        return self.session_manager.session.query(CatTiporelacionSat).filter(
            and_(
                CatTiporelacionSat.tiporelacion_sat == tiporelacion,
                CatTiporelacionSat.object_status_id == Generico.ACTIVO.value
            )
        ).first()
    

