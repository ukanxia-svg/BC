import logging
from typing import List, Optional, Dict, Any, Tuple
from decimal import Decimal

from infrastructure.dynamo_service import DynamoService
from domain.entities.payments.payment_record import PaymentRecord

logger = logging.getLogger(__name__)


def decimal_default(obj):
    if isinstance(obj, Decimal):
        return float(obj)
    raise TypeError


class DynamoPaymentRecordsRepository:
    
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
