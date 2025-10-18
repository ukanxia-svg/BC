from infrastructure.dynamo_service import DynamoService
import logging

class PaymentRecordInvoiceExternalRepository:
    def __init__(self):
        self.table_name = "payment_record_invoice"
        self.dynamo_service = DynamoService()
    
    def insert(self, attributes):
        try:
            response = self.dynamo_service.create(self.table_name, {
                "event": attributes.get("event"),
                "payment_record_invoice_id": attributes.get("payment_record_invoice_id"),
                "payment_record_id": attributes.get("payment_record_id"),
                "invoice_id": attributes.get("invoice_id"),
                "customer_id": attributes.get("customer_id"),
                "company_id": attributes.get("company_id"),
                "subsidiary_id": attributes.get("subsidiary_id"),
                "payment_date": attributes.get("payment_date"),
                "payment_invoice_relation_date": attributes.get("payment_invoice_relation_date"),
                "amount_related": attributes.get("amount_related"),
                "cat_conversion_type_id": attributes.get("cat_conversion_type_id"),
                "exchange_rate": attributes.get("exchange_rate"),
                "tax_id": attributes.get("tax_id"),
                "reference_bankfeed": attributes.get("reference_bankfeed"),
                "cat_moneda_sat_id": attributes.get("cat_moneda_sat_id"),
                "financial_expense": attributes.get("financial_expense"),
                "amount_total": attributes.get("amount_total"),
                "amount_tax": attributes.get("amount_tax"),
                "amount_retention": attributes.get("amount_retention"),
                "created_by": attributes.get("created_by"),
                "updated_by": attributes.get("updated_by"),
                "created_at": attributes.get("created_at"),
                "updated_at": attributes.get("updated_at"),
            })

            return response
        except Exception as e:
            logging.error(f"Error inserting payment_record_invoice: {e}", exc_info=True)
            raise
        
    def update(self, key, payment_record_invoice):
        try:
            return self.dynamo_service.update_item(self.table_name, key, payment_record_invoice)
        
        except Exception as e:
            logging.error(f"Error updating payment_record_invoice: {e}", exc_info=True)
            raise

