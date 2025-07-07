from domain.strategies.catalog_generic.catalog_generic_strategy import (
    CatClaveunidadSatFilterStrategy, CatInvoiceOperationClassFilterStrategy,
    CatInvoiceSubTypesFilterStrategy, CatInvoicingTypesFilterStrategy, CatMetodoPagoSatFilterStrategy, CatMotivoCancelacionFilterStrategy,
    CatUsoCfdiSatFilterStrategy, GeneralStatusFilterStrategy,
    SubsidiaryTaxesFilterStrategy, CatFormaPagoSatFilterStrategy
)


class FilterStrategyFactory:
    @staticmethod
    def get_strategy(model_class_name):
        if 'CatTaxes' in model_class_name:
            return SubsidiaryTaxesFilterStrategy()
        if 'CatClaveunidadSat' in model_class_name:
            return CatClaveunidadSatFilterStrategy()
        if 'CatInvoicingTypes' in model_class_name:
            return CatInvoicingTypesFilterStrategy()
        if 'CatInvoiceSubTypes' in model_class_name:
            return CatInvoiceSubTypesFilterStrategy()
        if 'CatInvoiceOperationClass' in model_class_name:
            return CatInvoiceOperationClassFilterStrategy()
        if 'CatUsocfdiSat' in model_class_name:
            return CatUsoCfdiSatFilterStrategy()
        if 'CatFormaPagoSat' in model_class_name:
            return CatFormaPagoSatFilterStrategy()
        if 'CatMetodoPagoSat' in model_class_name:
            return CatMetodoPagoSatFilterStrategy()
        if 'CatMotivocancelacionSat' in model_class_name:
            return CatMotivoCancelacionFilterStrategy()
        
        return GeneralStatusFilterStrategy()

