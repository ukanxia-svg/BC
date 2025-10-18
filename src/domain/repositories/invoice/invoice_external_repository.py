import logging
from infrastructure.dynamo_service import DynamoService

class InvoiceExternalRepository:
    def __init__(self):
        self.table_name = "invoices"
        self.dynamo_service = DynamoService()

    def insert(self, invoice):
        try:
            response = self.dynamo_service.create(self.table_name, {
                "event": invoice.get("event"),
                "customer_id": invoice.get("customer_id"),
                "date_invoiceid": invoice.get("date_invoiceid"),
                "invoice_id": invoice.get("invoice_id"),
                "folio": invoice.get("folio"),
                "formatted_folio": invoice.get("formatted_folio"),
                "date_invoice": invoice.get("date_invoice"),
                "month": invoice.get("month"),
                "object_status_id": invoice.get("object_status_id"),
                "customer_short_name": invoice.get("customer_short_name"),
                "name": invoice.get("name"),
                "customer_name": invoice.get("customer_name"),
                "company_id": invoice.get("company_id"),
                "company_name": invoice.get("company_name"),
                "subsidiary_id": invoice.get("subsidiary_id"),
                "subsidiary_name": invoice.get("subsidiary_name"),
                "cat_moneda_sat_id": invoice.get("cat_moneda_sat_id"),
                "moneda": invoice.get("moneda"),
                "total": invoice.get("total"),
                "subtotal": invoice.get("subtotal"),
                "iva_amount": invoice.get("iva_amount"),
                "iva_cat_taxes_id": invoice.get("iva_cat_taxes_id"),
                "iva_tax_percentage": invoice.get("iva_tax_percentage"),
                "balance": invoice.get("balance"),
                "observations": invoice.get("observations"),
                "contract_id": invoice.get("contract_id"),
                "contract_short_name": invoice.get("contract_short_name"),
                "cat_country_id": invoice.get("cat_country_id"),
                "pais": invoice.get("pais"),
                "region_id": invoice.get("region_id"),
                "region": invoice.get("region"),
                "invoice_status": invoice.get("invoice_status"),
                "created_by": invoice.get("created_by"),
                "updated_by": invoice.get("updated_by"),
                "created_at": invoice.get("created_at"),
                "updated_at": invoice.get("updated_at"),
            })

            return response
        except Exception as e:
            invoice_id = invoice.get("invoice_id", "unknown")
            logging.error(f"Error inserting invoice {invoice_id}: {e}")
            raise RuntimeError(f"Could not insert invoice {invoice_id}")

    def update(self, invoice_id, attributes):
        key = { "invoice_id": invoice_id }
        try:
            response = self.dynamo_service.update_item(self.table_name, key, attributes)
            return response
        except Exception as e:
            logging.error(f"Error updating invoice {invoice_id}: {e}")
            raise RuntimeError(f"Could not update invoice {invoice_id}")
