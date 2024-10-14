from domain.entities.base_entity import ModelBase
from domain.entities.catalogs.cat_claveunidad_sat import CatClaveunidadSat
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from sqlmodel import select, Session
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

            model_class = MODEL_MAP[model_class_name]

            if model_class:
                query = select(model_class)

                if 'SubsidiaryTaxes' in model_class_name:
                    query = select(CatTaxes).join(model_class, model_class.cat_tax_id == CatTaxes.cat_tax_id)
                
                if 'CatClaveunidadSubsidiary' in model_class_name:
                    query = select(CatClaveunidadSat).join(model_class, model_class.cat_clave_unidad_sat_id == CatClaveunidadSat.cat_claveunidad_sat_id)

                if model_class_name == "SubsidiaryInvoiceTypes":
                    query = select(CatInvoicingTypes).join(model_class, model_class.cat_invoice_type_id == CatInvoicingTypes.cat_invoice_type_id)
                
                # Filtrar por status y subsidiary_id
                if status: 
                    query = query.where(model_class.object_status_id == status)

                if subsidiary_id:
                    query = query.where(model_class.subsidiary_id == subsidiary_id)

                # exec query
                instances = self.session_manager.session.exec(query).all()
                
                # Excluir relaciones y campos de ModelBase
                results[model_class_name] = [
                    {key: value for key, value in instance.model_dump().items() 
                    if key not in ModelBase.__fields__ and not isinstance(value, (Session, list))} 
                    for instance in instances]

        return results