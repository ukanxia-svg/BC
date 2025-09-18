from infrastructure.dynamo_service import DynamoService
import logging
from typing import List, Optional, Dict, Any, Tuple
from decimal import Decimal
from domain.entities.payments.payment_record import PaymentRecord

logger = logging.getLogger(__name__)


def decimal_default(obj):
    if isinstance(obj, Decimal):
        return float(obj)
    raise TypeError

class PaymentRecordExternalRepository:
    def __init__(self):
        self.table_name = "payment_records"
        self.dynamo_service = DynamoService()
    
    def insert(self, attributes):
        try:
            response = self.dynamo_service.create(self.table_name, {
                "event": attributes.get("event"),
                "date_paymentid": attributes.get("date_paymentid"),
                "payment_record_id": attributes.get("payment_record_id"),
                "date_payment_record": attributes.get("date_payment_record"),
                "customer_id": attributes.get("customer_id"),
                "customer_short_name": attributes.get("customer_short_name"),
                "name": attributes.get("name"),
                "company_id": attributes.get("company_id"),
                "company_name": attributes.get("company_name"),
                "subsidiary_id": attributes.get("subsidiary_id"),
                "subsidiary_name": attributes.get("subsidiary_name"),
                "cat_moneda_sat_id": attributes.get("cat_moneda_sat_id"),
                "moneda": attributes.get("moneda"),
                "total_amount": attributes.get("total_amount"),
                "subtotal_amount": attributes.get("subtotal_amount"),
                "cat_tax_id": attributes.get("cat_tax_id"),
                "iva_tax_percentage": attributes.get("iva_tax_percentage"),
                "tax_amount": attributes.get("tax_amount"),
                "financial_expense": attributes.get("financial_expense"),
                "retention": attributes.get("retention"),
                "reference_bankfeed": attributes.get("reference_bankfeed"),
                "bank_account": attributes.get("bank_account"),
                "object_status_id": attributes.get("object_status_id"),
                "invoice_status": attributes.get("invoice_status"),
                "cat_formapago_sat_id": attributes.get("cat_formapago_sat_id"),
                "formapago_sat": attributes.get("formapago_sat"),
                "proof_payment": attributes.get("proof_payment"),
                "proof_payment_archive": attributes.get("proof_payment_archive"),
                "proof_payment_date": attributes.get("proof_payment_date"),
                "proof_retention": attributes.get("proof_retention"),
                "proof_retention_archive": attributes.get("proof_retention_archive"),
                "proof_retention_date": attributes.get("proof_retention_date"),
                "proof_extra": attributes.get("proof_extra"),
                "proof_extra_archive": attributes.get("proof_extra_archive"),
                "proof_extra_date": attributes.get("proof_extra_date"),
                "user_id": attributes.get("user_id"),
                "reason_rejection": attributes.get("reason_rejection"),
                "process_date": attributes.get("process_date"),
                "created_by": attributes.get("created_by"),
                "updated_by": attributes.get("updated_by"),
                "created_at": attributes.get("created_at"),
                "updated_at": attributes.get("updated_at"),
            })
            
            return response
        except Exception as e:
            raise RuntimeError(f"Failed to insert payment record: {str(e)}")
        
    def update(self, key, attributes):
        try:
            response = self.dynamo_service.update_item(self.table_name, key, {
                "payment_record_id": attributes.get("payment_record_id"),
                "date_payment_record": attributes.get("date_payment_record"),
                "customer_short_name": attributes.get("customer_short_name"),
                "name": attributes.get("name"),
                "company_id": attributes.get("company_id"),
                "company_name": attributes.get("company_name"),
                "subsidiary_id": attributes.get("subsidiary_id"),
                "subsidiary_name": attributes.get("subsidiary_name"),
                "cat_moneda_sat_id": attributes.get("cat_moneda_sat_id"),
                "moneda": attributes.get("moneda"),
                "total_amount": attributes.get("total_amount"),
                "subtotal_amount": attributes.get("subtotal_amount"),
                "cat_tax_id": attributes.get("cat_tax_id"),
                "iva_tax_percentage": attributes.get("iva_tax_percentage"),
                "tax_amount": attributes.get("tax_amount"),
                "financial_expense": attributes.get("financial_expense"),
                "retention": attributes.get("retention"),
                "reference_bankfeed": attributes.get("reference_bankfeed"),
                "bank_account": attributes.get("bank_account"),
                "object_status_id": attributes.get("object_status_id"),
                "invoice_status": attributes.get("invoice_status"),
                "cat_formapago_sat_id": attributes.get("cat_formapago_sat_id"),
                "formapago_sat": attributes.get("formapago_sat"),
                "proof_payment": attributes.get("proof_payment"),
                "proof_payment_archive": attributes.get("proof_payment_archive"),
                "proof_payment_date": attributes.get("proof_payment_date"),
                "proof_retention": attributes.get("proof_retention"),
                "proof_retention_archive": attributes.get("proof_retention_archive"),
                "proof_retention_date": attributes.get("proof_retention_date"),
                "proof_extra": attributes.get("proof_extra"),
                "proof_extra_archive": attributes.get("proof_extra_archive"),
                "proof_extra_date": attributes.get("proof_extra_date"),
                "user_id": attributes.get("user_id"),
                "reason_rejection": attributes.get("reason_rejection"),
                "process_date": attributes.get("process_date"),
                "created_by": attributes.get("created_by"),
                "updated_by": attributes.get("updated_by"),
                "created_at": attributes.get("created_at"),
                "updated_at": attributes.get("updated_at"),
            })
            return response
        
        except Exception as e:
            raise RuntimeError(f"Failed to update payment record: {str(e)}")


class PaymentRecordsRepositoryPortalInternal:

    def __init__(self, dynamo_service: DynamoService = None):
        self.dynamo_service = dynamo_service or DynamoService()
        self.table_name = "payment_records"
    
    def get_payment_record_by_id(self, payment_record_id: str, customer_id: str) -> Optional[Dict[str, Any]]:
        try:
            response = self.dynamo_service.query(
                table_name=self.table_name,
                key={"customer_id": customer_id},
                filter={"payment_record_id": payment_record_id}
            )
            items = response.get('items', [])
            
            if not items:
                return None
                
            return items[0]
        except Exception as e:
            logger.error(f"Error getting payment record by ID {payment_record_id}: {e}")
            raise e
    
    def list_payment_records_by_customer_id(self, customer_id: str, limit: int = None) -> List[Dict[str, Any]]:
        try:
            response = self.dynamo_service.query(
                table_name=self.table_name,
                key={"customer_id": customer_id},
                limit=limit
            )
            items = response.get('items', [])
            return items
        except Exception as e:
            logger.error(f"Error listing payment records for customer {customer_id}: {e}")
            raise e
    
    def paginate(self, customer_id: str, page: int = 1, max_rows: int = 10, 
                 prioritize: bool = True) -> Tuple[List[Dict[str, Any]], int, Optional[Dict[str, Any]]]:
        try:
            all_items = []
            last_evaluated_key = None
            
            while True:
                query_kwargs = {
                    "table_name": self.table_name,
                    "key": {"customer_id": customer_id},
                    "limit": 1000
                }
                
                if last_evaluated_key:
                    query_kwargs["exclusive_start_key"] = last_evaluated_key
                
                response = self.dynamo_service.query(**query_kwargs)
                
                batch_items = response.get('items', [])
                all_items.extend(batch_items)
                
                last_evaluated_key = response.get('cursor')
                if not last_evaluated_key:
                    break
            
            start_index = (page - 1) * max_rows
            end_index = start_index + max_rows
            
            paginated_items = all_items[start_index:end_index]
            
            next_cursor = None
            if end_index < len(all_items):
                next_cursor = {"page": page + 1}
            
            return paginated_items, len(all_items), next_cursor
            
        except Exception as e:
            logger.error(f"Error paginating payment records for customer {customer_id}: {e}")
            return [], 0, None
