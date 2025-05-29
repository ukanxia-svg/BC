import json
import logging
import pprint

from result import Err, Ok

from application.actions.custom_action import register_action
from domain.entities.invoice.invoices import Invoices
from domain.repositories.invoice.invoice_external_repository import InvoiceExternalRepository
from domain.repositories.invoice.invoice_repository import InvoiceRepository
from infrastructure.session_manager import SessionManager

logger = logging.getLogger(__name__)

@register_action("billing-collect.payments-ext-invoices.sync.in")
def migrate_invoices_to_external_payments(data, context):
    try:
        with SessionManager() as session_manager:    
            invoice_repository = InvoiceRepository(Invoices, session_manager)
            invoices = invoice_repository.get_invoices_for_sync_by_customer_id([
                "01904ccf-cc9d-7fea-8d34-3349a2d88ed0", # Bayer
                "01904ccf-c143-75b2-9eff-4db3f256d318", # Nueva elektra
                "01904ccf-7f24-78db-a9dc-23678d3b9443", # PRODUCCIONES DOPAMINA
                "01904ccf-4477-70f3-9414-a77024818c2c" # Publico en general
            ])

            invoice_external_repository = InvoiceExternalRepository()
            
            sync_payload = [
                {
                     "event": "billing-collect.invoice.created",
                     "invoice_id": invoice.get("invoice_id"),
                     "customer_id": invoice.get("customer_id"),
                     "date_invoiceid": f"{invoice.get('date_invoice')}-{invoice.get('invoice_id')}",
                     "balance": invoice.get("balance"),
                     "cat_country_id": invoice.get('customer_address').get("cat_country_id"),
                     "cat_moneda_sat_id": invoice.get("cat_moneda_sat_id"),
                     "company_id": invoice.get("company_id"),
                     "company_name": invoice.get("company").get("name"),
                     "name": invoice.get("customer").get("name"),
                     "customer_name": invoice.get("customer_names").get("customer_name"),
                     "customer_short_name": invoice.get("customer").get("short_name"),
                     "date_invoice": invoice.get("date_invoice"),
                     "folio": invoice.get("folio"),
                     "formatted_folio": invoice.get("invoice_fixed_data").get("formatted_folio", None),
                     "invoice_status": invoice.get("cat_status").get('name'),
                     "iva_cat_taxes_id": invoice.get("iva_cat_taxes_id"),
                     "iva_tax_percentage": invoice.get("iva_cat_taxes").get("tax_percentage"),
                     "iva_amount": invoice.get("iva_amount"),
                     "moneda": invoice.get("moneda").get("short_name"),
                     "month": int(invoice.get('date_invoice').strftime("%m")),
                     "object_status_id": invoice.get("object_status_id"),
                     "observations": invoice.get("observations"),
                     "pais": invoice.get('country').get("name"),
                     "payment_record_id": None,
                     "pdfUrl": None,
                     "region": invoice.get('region').get("name"),
                     "region_id": invoice.get('region').get("cat_region_id"),
                     "subsidiary_id": invoice.get("subsidiary_id"),
                     "subsidiary_name": invoice.get("subsidiary").get("name"),
                     "subtotal": invoice.get("subtotal"),
                     "total": invoice.get("total"),
                     "created_at": invoice.get("created_at", None),
                     "created_by": invoice.get("created_by", None),
                     "updated_at": invoice.get("updated_at", None),
                     "updated_by": invoice.get("updated_by", None),
                }
                for invoice in invoices
            ]
            
            for invoice_sync in sync_payload:
                for attempt in range(1, 4):
                    try:
                        invoice_external_repository.insert(invoice_sync)
                        print("Inserted invoice sync:")
                        pprint.pprint(invoice_sync)
                        print("------------------------")
                        break
                    except Exception as err:
                        logger.error(f"Attempt {attempt} failed for invoice {invoice_sync.get('invoice_id')}: {err}")
                        if attempt == 3:
                            logger.error(f"Giving up after 3 attempts for invoice {invoice_sync.get('invoice_id')}")
        
        return Ok('Invoices synced successfully')
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}", exc_info=True, stack_info=True)
        return Err(f"Unexpected error: {str(e)}")