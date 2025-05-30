

from domain.aggregates.InvoiceAggregate import InvoiceAggregate
from domain.entities2.Invoices.XmlEntity import ElectronicPostmarkSend


def map_to_electronic_postmark_xml(aggregate: InvoiceAggregate) -> ElectronicPostmarkSend:
    return ElectronicPostmarkSend(
            cfdi_id=aggregate.electronic_postmark.cfdi_id,
            electronic_postmark_id=aggregate.electronic_postmark.electronic_postmark_id,
            tracking_folio=aggregate.electronic_postmark.tracking_folio,
        )