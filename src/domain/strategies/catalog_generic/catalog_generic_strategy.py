from abc import ABC, abstractmethod

from domain.entities.catalogs.cat_clave_unidad_subsidiary import CatClaveunidadSubsidiary
from domain.entities.catalogs.cat_regimenfiscal_usocfdi_sat import RegimenfiscalUsocfdiSat
from domain.entities.catalogs.subsidiary_taxes import SubsidiaryTaxes
from domain.entities.invoice.subsidiary_invoice_types import SubsidiaryInvoiceTypes

class CatalogFilterStrategy(ABC):
    @abstractmethod
    def apply_filters(self, query, catalog, model_class):
        pass

class SubsidiaryTaxesFilterStrategy(CatalogFilterStrategy):
    def apply_filters(self, query, catalog, model_class):
        subsidiary_id = catalog.get('subsidiary_id')
        status = catalog['status']
        return (
            query.join(SubsidiaryTaxes, model_class.cat_tax_id == SubsidiaryTaxes.cat_tax_id)
                 .where(SubsidiaryTaxes.subsidiary_id == subsidiary_id, SubsidiaryTaxes.object_status_id == status)
        )

class CatClaveunidadSatFilterStrategy(CatalogFilterStrategy):
    def apply_filters(self, query, catalog, model_class):
        subsidiary_id = catalog.get('subsidiary_id')
        status = catalog['status']
        return (
            query.join(CatClaveunidadSubsidiary, model_class.cat_claveunidad_sat_id == CatClaveunidadSubsidiary.cat_clave_unidad_sat_id)
                 .where(CatClaveunidadSubsidiary.subsidiary_id == subsidiary_id, CatClaveunidadSubsidiary.object_status_id == status)
        )
    
class CatInvoicingTypesFilterStrategy(CatalogFilterStrategy):
    def apply_filters(self, query, catalog, model_class):
        subsidiary_id = catalog.get('subsidiary_id')
        status = catalog['status']
        return (
            query.join(SubsidiaryInvoiceTypes, model_class.cat_invoice_type_id == SubsidiaryInvoiceTypes.cat_invoice_type_id)
                 .where(SubsidiaryInvoiceTypes.subsidiary_id == subsidiary_id, SubsidiaryInvoiceTypes.object_status_id == status)
        )

class GeneralStatusFilterStrategy(CatalogFilterStrategy):
    def apply_filters(self, query, catalog, model_class):
        status = catalog.get('status')
        if status:
            return query.where(model_class.object_status_id == status)
        return query
    
class CatInvoiceSubTypesFilterStrategy(CatalogFilterStrategy):
    def apply_filters(self, query, catalog, model_class):
        cat_invoice_type_id = catalog.get('cat_invoice_type_id')
        if cat_invoice_type_id:
            return query.where(model_class.cat_invoice_type_id == cat_invoice_type_id)
        return query


class CatInvoiceOperationClassFilterStrategy(CatalogFilterStrategy):
    def apply_filters(self, query, catalog, model_class):
        cat_invoice_subcategory_id = catalog.get('cat_invoice_subcategory_id')
        if cat_invoice_subcategory_id:
            return query.where(model_class.cat_invoice_subcategory_id == cat_invoice_subcategory_id)
        return query

class CatUsoCfdiSatFilterStrategy(CatalogFilterStrategy):
    def apply_filters(self, query, catalog, model_class):
        cat_regimenfiscal_sat_id = catalog.get('cat_regimenfiscal_sat_id')
        if cat_regimenfiscal_sat_id:
            return query.join(RegimenfiscalUsocfdiSat, model_class.cat_usocfdi_sat_id == RegimenfiscalUsocfdiSat.cat_usocfdi_sat_id).where(RegimenfiscalUsocfdiSat.cat_regimenfiscal_sat_id == cat_regimenfiscal_sat_id)
        return query

class CatFormaPagoSatFilterStrategy(CatalogFilterStrategy):
    def apply_filters(self, query, catalog, model_class):
        return query.where(model_class.formapago_sat.is_not(None))