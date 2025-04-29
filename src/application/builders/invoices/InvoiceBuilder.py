from decimal import Decimal
from application.factories.TaxPipelineFactory import build_pipeline
from domain.aggregates import InvoiceAggregate
from domain.entities2.Invoices.InvoiceClassificationEntity import InvoiceClassification
from domain.entities2.Invoices.InvoiceDetailsEntity import InvoiceDetails
from domain.entities2.Invoices.InvoiceEntity import Invoices
from domain.entities2.Invoices.InvoiceFixedDataEntity import InvoiceFixData
from domain.factory.TaxStrategyFactory import TaxStrategyFactory


class InvoiceBuilder:
    def __init__(self, data: dict, repositories: dict):
        self.data = data
        self.email = data.get("email")
        self.repos = repositories
        self.aggregate = InvoiceAggregate(
            invoice=Invoices(invoice_id=None, created_by=data.get("email"), updated_by=data.get("email")),
            fixed_data=None,
            details=[],
            totals={}
        )

    def with_fixed_data(self):
        payload = self.data.get("invoice_fixed_data")
        self.aggregate.fixed_data = InvoiceFixData(**payload)
        self.aggregate.invoice.customer_id = payload["customer_id"]
        return self

    def with_details(self):
        detail_payloads = self.data.get("invoice_details", [])

        for item in detail_payloads:
            quantity = Decimal(item.get("quantity", "0"))
            unit_price = Decimal(item.get("unit_price", "0"))
            discount = Decimal(item.get("discount", "0"))

            gross_subtotal = quantity * unit_price
            net_subtotal = gross_subtotal - discount
            tax_strategies = TaxStrategyFactory.get_strategies(item, base_amount=net_subtotal)
            build_pipeline(subsidiary_id=self.data.get("subsidiary_id", 1))

            iva_amount = Decimal("0.00")
            ieps_amount = Decimal("0.00")
            iva_amount_withheld = Decimal("0.00")

            for tax in tax_strategies:
                if tax["type"] == "iva":
                    iva_amount = tax["amount"]
                elif tax["type"] == "ieps":
                    ieps_amount = tax["amount"]
                elif tax["type"] == "iva_withheld":
                    iva_amount_withheld = tax["amount"]

            detail = InvoiceDetails(
                quantity=str(quantity),
                unit_price=str(unit_price),
                discount=str(discount),
                subtotal=str(gross_subtotal),
                total=str(net_subtotal),
                iva_amount=str(round(iva_amount, 2)),
                ieps_amount=str(round(ieps_amount, 2)),
                iva_amount_withheld=str(round(iva_amount_withheld, 2)),
                description=item.get("description"),
                cat_claveunidad_sat_id=item.get("cat_claveunidad_sat_id"),
                cat_producto_servicio_id=item.get("cat_producto_servicio_id"),
                cuenta_predial_numero=item.get("cuenta_predial_numero", ""),
                objeto_impuesto=item.get("objeto_impuesto"),
                numero_identificacion=item.get("numero_identificacion", "0"),
                cost_center=item.get("cost_center"),
                local_tax_factor=item.get("local_tax_factor"),
                local_tax_fee=item.get("local_tax_fee"),
            )

            self.aggregate.details.append(detail)

        return self

    #def with_totals(self):
    #    subtotal = sum(Decimal(d.subtotal) for d in self.aggregate.details)
    #    discount = sum(Decimal(d.discount) for d in self.aggregate.details)
    #    iva = sum(Decimal(d.iva_amount) for d in self.aggregate.details)
    #    ieps = sum(Decimal(d.ieps_amount) for d in self.aggregate.details)
    #    retenido = sum(Decimal(d.iva_amount_withheld) for d in self.aggregate.details)

    #    base = subtotal - discount
    #    total = base + iva + ieps - retenido

    #    self.aggregate.totals = {
    #        "subtotal": str(round(subtotal, 2)),
    #        "discount": str(round(discount, 2)),
    #        "iva": str(round(iva, 2)),
    #        "ieps": str(round(ieps, 2)),
    #        "retenciones": str(round(retenido, 2)),
    #        "total": str(round(total, 2))
    #    }

    #    self.aggregate.invoice.subtotal = self.aggregate.totals["subtotal"]
    #    self.aggregate.invoice.total = self.aggregate.totals["total"]
    #    self.aggregate.invoice.iva_amount = self.aggregate.totals["iva"]
    #    self.aggregate.invoice.ieps_amount = self.aggregate.totals["ieps"]
    #    self.aggregate.invoice.amount_retained = self.aggregate.totals["retenciones"]
    #    self.aggregate.invoice.discount = self.aggregate.totals["discount"]
    #    return self

    def with_classification(self):
        payload = self.data.get("invoice_classification")
        self.aggregate.classification = InvoiceClassification(**payload)
        self.aggregate.invoice.classification_id = payload["invoice_classification_id"]
        return self
    
    def with_addendas(self):
        payload = self.data.get("invoice_addendas")
        # Addenda logic can be implemented here
        return self
		

    def build(self) -> InvoiceAggregate:
        return self.aggregate
