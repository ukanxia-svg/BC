
from application.builders.InvoiceNationalBuilder import NationalInvoiceBuilder
from domain.utils.constants import Subsidiaries


class InvoiceBuilderFactory:
    @staticmethod
    def create(subidiary_id: str, data: dict, email: str, repositories: dict):
        if subidiary_id == Subsidiaries.NACIONAL:
            return NationalInvoiceBuilder(data, email, repositories)
        if subidiary_id == Subsidiaries.GUATEMALA:
            return GuatemalaInvoiceBuilder(data, email, repositories)
        raise ValueError(f"Tipo de factura no soportado: {subidiary_id}")