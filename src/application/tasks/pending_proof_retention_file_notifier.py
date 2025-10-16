import logging
from datetime import datetime, timedelta, timezone

from domain.repositories.payments.payment_record import PaymentRecordRepository
from infrastructure.session_manager import SessionManager
from infrastructure.utils.synthetic_event import invoke_business_event

logger = logging.getLogger(__name__)

def run():
    logger.info("Starting pending proof retention file notifier task")
    
    with SessionManager() as session_manager:
        cutoff_datetime = datetime.now(timezone.utc) - timedelta(days=90)
        
        logger.info(f"Fetching payment records without proof of retention older than: {cutoff_datetime.strftime('%Y-%m-%d %H:%M:%S')}")
        payment_record_repository = PaymentRecordRepository(session_manager)

        payment_records = payment_record_repository.list_payment_records_without_proof_retention_older_than(cutoff_datetime)

        logger.info(f"Found {len(payment_records)} payment records without proof retention older than 90 days")

        if not payment_records:
            logger.info("No payment records found. Task completed.")
            return
            
        try:
            total_amount_overall = sum(float(r.get('total_amount', 0) or 0) for r in payment_records)
        except (ValueError, TypeError) as e:
            logger.warning(f"Error calculating total amount: {e}. Using 0.0 as fallback.")
            total_amount_overall = 0.0
            
        logger.info(
            f"Pending proof retention | total_records={len(payment_records)} | total_amount={total_amount_overall:.2f}"
        )

        groups = _group_records_by_customer(payment_records)
        
        all_payment_record_ids = [r.get('payment_record_id') for r in payment_records if r.get('payment_record_id')]
        
        logger.debug(f"Fetching invoices for {len(all_payment_record_ids)} payment records")
        
        invoices_by_payment_record = payment_record_repository.fetch_invoices_for_payment_records(all_payment_record_ids)
        
        total_invoices = sum(len(invoices) for invoices in invoices_by_payment_record.values())
        logger.debug(f"Found {total_invoices} invoices related to payment records")
        
        _attach_invoices_to_records(groups, invoices_by_payment_record)
        
        logger.info(f"Pending proof retention | total_customers={len(groups)}")
        
        _send_notifications_to_customers(groups)


def _group_records_by_customer(payment_records: list) -> dict:
    """Group payment records by customer_id."""
    groups = {}
    for payment_record in payment_records:
        customer_id = payment_record["customer_id"]
        groups.setdefault(customer_id, {
            "payment_records": [],
            "customer_short_name": payment_record.get("customer_short_name"),
            "company_name": payment_record.get("company_name")
        })
        groups[customer_id]["payment_records"].append(payment_record)
    return groups


def _attach_invoices_to_records(groups: dict, invoices_by_payment_record: dict) -> None:
    """Attach invoices to their corresponding payment records."""
    for customer_id, info in groups.items():
        for payment_record in info["payment_records"]:
            payment_record_id = payment_record.get('payment_record_id')
            payment_record['invoices'] = invoices_by_payment_record.get(payment_record_id, [])


def _send_notifications_to_customers(groups: dict) -> None:
    """Send notifications to each customer group."""
    event_name = "billing-collect.pending-proof-retention.notify.in"
    
    for customer_id, info in groups.items():
        records = info["payment_records"]
        count = len(records)
        total_amount = sum(float(r.get("total_amount", 0) or 0) for r in records)
        subject = "Pending Proof Retention Notification"
        customer_label = info.get("customer_short_name") or customer_id
        
        total_invoices = sum(len(record.get('invoices', [])) for record in records)
        
        logger.info(
            f"Pending proof retention | customer_id={customer_id} | records={count} | invoices={total_invoices} | total_amount={total_amount:.2f}"
        )
        
        message = (
            f"Customer {customer_label} has {count} payment records older than 90 days without proof of retention."
        )

        clean_records = [
            {
                'payment_record_id': r['payment_record_id'],
                'customer_id': r['customer_id'],
                'name': r.get('customer_short_name') or r.get('customer_name'),  # Proto field 7
                'company_name': r.get('company_name'),  # Proto field 4
                'bank_account': r.get('bank_account'),
                'reference_bankfeed': r.get('reference_bankfeed'),
                'total_amount': r['total_amount'],
                'created_at': r['created_at'],
                'invoices': r.get('invoices', [])
            }
            for r in records
        ]

        payload = {
            "customer_id": str(customer_id),
            "subject": subject,
            "message": message,
            "payment_records_count": count,
            "payment_records_total_amount": total_amount,
            "payment_records": clean_records,
        }

        response = invoke_business_event(event=event_name, payload=payload)
        
        logger.debug(f"Notification sent for customer {customer_id}: {response.get('message', 'OK')}")
    
if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    run()
