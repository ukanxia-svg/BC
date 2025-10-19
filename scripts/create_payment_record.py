"""
This script creates payment records for a specified customer, grouping 1-2 random invoices per payment record
to populate the database for testing and development purposes.

Usage:
    python scripts/create_payment_record.py <customer_id> [--reference <bank_reference>] [--account <bank_account>] [--months <months>]

Note:
    Ensure you have the necessary environment variables set for database access,
    you can use a launch.json of dotenv file using dotenv preloading the variables
    before running this script.

Env:
    # Remember you need the necessary settings to launch the worker.
    PYTHONPATH="src" # Ensure src is in PYTHONPATH


Example:
    dotenv -e .env -- python scripts/create_payment_record.py 01904ccf-c143-75b2-9eff-4db3f256d318 --reference "012345678987654321" --account "000000" --months 3
"""

import logging
import argparse
import random
from datetime import datetime, timezone
from decimal import Decimal
from uuid_extensions import uuid7
import pendulum

from infrastructure.session_manager import SessionManager
from domain.entities.invoice.invoices import Invoices
from domain.repositories.invoice.invoice_repository import InvoiceRepository
from infrastructure.utils.synthetic_event import invoke_business_event
from domain.utils.constants import TZ, CatConversionType

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - [%(levelname)s] - %(name)s - %(filename)s:%(lineno)d - %(funcName)s() - %(message)s'
)
logger = logging.getLogger(__name__)

def create_payment_record(customer_id, reference_bankfeed=None, bank_account=None, months=3):
    """Create payment records with random invoice grouping for testing purposes."""
    config = _get_default_config(reference_bankfeed, bank_account)
    
    _print_header(months, customer_id, config['reference_bankfeed'], config['bank_account'])
    
    with SessionManager() as session_manager:
        invoice_repository = InvoiceRepository(Invoices, session_manager)
        date_from = pendulum.now(tz=TZ).subtract(months=months)
        logger.info(f"   Date range: {date_from.format('YYYY-MM-DD')} to {pendulum.now(tz=TZ).format('YYYY-MM-DD')}\n")
        
        invoices = invoice_repository.get_invoices_for_sync_by_customer_id([customer_id])
        if not invoices:
            logger.info("❌ No invoices found. Aborting.")
            return
        
        filtered_invoices = _filter_invoices_by_date(invoices, date_from)
        
        if not filtered_invoices:
            logger.info(f"❌ No invoices in last {months} month(s). Aborting.")
            return
        
        logger.info(f"✓ Found {len(filtered_invoices)} invoice(s)\n")
        
        invoices_by_customer = _group_invoices_by_customer(filtered_invoices)
        logger.info(f"📊 Grouped into {len(invoices_by_customer)} customer(s)\n")
        
        for cust_id, customer_invoices in invoices_by_customer.items():
            _process_customer_invoices(cust_id, customer_invoices, config)
    
    logger.info(f"\n{'='*80}")
    logger.info("🎉 Done!")


def _get_default_config(reference_bankfeed, bank_account):
    """Get default configuration values."""
    return {
        'author': "scripts@kodevox.com",
        'reference_bankfeed': reference_bankfeed or "012345678987654321",
        'bank_account': bank_account or "777777",
        'cat_formapago_sat_id': "01905bd5-9692-76df-b185-7d4ba25d5639",
        'user_id': "019567eb-817e-7646-944a-5b4d4a9af83a",
        'object_status_id': "01905186-4fef-7df6-ac0b-435efd5823c3"
    }


def _print_header(months, customer_id, reference_bankfeed, bank_account):
    """Print script header information."""
    logger.info(f"📋 Fetching invoices from the last {months} month(s)...")
    logger.info(f"   Customer ID: {customer_id}")
    logger.info(f"   Reference: {reference_bankfeed}")
    logger.info(f"   Bank Account: {bank_account}\n")


def _filter_invoices_by_date(invoices, date_from):
    """Filter invoices by date range."""
    filtered_invoices = []
    for inv in invoices:
        invoice_date = inv.get('date_invoice')
        if invoice_date:
            if not isinstance(invoice_date, (pendulum.DateTime, pendulum.Date)):
                invoice_date = pendulum.instance(invoice_date, tz=TZ)
            if isinstance(invoice_date, pendulum.Date) and not isinstance(invoice_date, pendulum.DateTime):
                invoice_date = pendulum.datetime(invoice_date.year, invoice_date.month, invoice_date.day, tz=TZ)
            if invoice_date.date() >= date_from.date():
                filtered_invoices.append(inv)
    return filtered_invoices


def _group_invoices_by_customer(invoices):
    """Group invoices by customer_id."""
    invoices_by_customer = {}
    for invoice in invoices:
        cust_id = invoice.get("customer_id")
        if cust_id not in invoices_by_customer:
            invoices_by_customer[cust_id] = []
        invoices_by_customer[cust_id].append(invoice)
    return invoices_by_customer


def _process_customer_invoices(cust_id, customer_invoices, config):
    """Process all invoices for a single customer."""
    logger.info(f"{'='*80}")
    logger.info(f"👤 Customer: {cust_id}")
    logger.info(f"   Name: {customer_invoices[0].get('customer', {}).get('name', 'N/A')}")
    logger.info(f"   Total Invoices: {len(customer_invoices)}")
    
    random.shuffle(customer_invoices)
    payment_records_created = 0
    total_invoices_processed = 0
    
    while customer_invoices:
        batch_size = random.choice([1, 2])
        batch_invoices = customer_invoices[:batch_size]
        customer_invoices = customer_invoices[batch_size:]
        
        if not batch_invoices:
            break
        
        _create_payment_record_for_batch(cust_id, batch_invoices, config)
        payment_records_created += 1
        total_invoices_processed += len(batch_invoices)
    
    logger.info(f"\n✅ Completed: {payment_records_created} payment_records, {total_invoices_processed} invoices\n")


def _create_payment_record_for_batch(cust_id, batch_invoices, config):
    """Create a single payment record for a batch of invoices."""
    first_invoice = batch_invoices[0]
    totals = _calculate_batch_totals(batch_invoices)
    
    payment_record_id = str(uuid7())
    current_datetime = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    
    payment_record = _build_payment_record_dict(
        payment_record_id, cust_id, first_invoice, totals, current_datetime, config
    )
    
    response_pr = invoke_business_event("billing-collect.payment-record.create.in", payment_record)
    
    if response_pr.get("error"):
        return
    
    payment_record_invoices = _build_payment_record_invoices(
        payment_record_id, cust_id, batch_invoices, first_invoice, current_datetime, config
    )
    
    for payment_record_invoice in payment_record_invoices:
        invoke_business_event("billing-collect.payment-record-invoice.create.in", payment_record_invoice)


def _calculate_batch_totals(batch_invoices):
    """Calculate total amounts for a batch of invoices."""
    total_amount = Decimal(0)
    subtotal_amount = Decimal(0)
    tax_amount = Decimal(0)
    
    for invoice in batch_invoices:
        total_amount += Decimal(str(invoice.get("total", 0) or 0))
        subtotal_amount += Decimal(str(invoice.get("subtotal", 0) or 0))
        tax_amount += Decimal(str(invoice.get("iva_amount", 0) or 0))
    
    return {
        'total_amount': total_amount,
        'subtotal_amount': subtotal_amount,
        'tax_amount': tax_amount
    }


def _build_payment_record_dict(payment_record_id, cust_id, first_invoice, totals, current_datetime, config):
    """Build payment record dictionary."""
    return {
        "payment_record_id": payment_record_id,
        "date_payment_record": datetime.now(timezone.utc).isoformat(),
        "customer_id": str(cust_id),
        "company_id": str(first_invoice.get("company_id")),
        "subsidiary_id": str(first_invoice.get("subsidiary_id")),
        "cat_moneda_sat_id": str(first_invoice.get("cat_moneda_sat_id")),
        "total_amount": float(totals['total_amount']),
        "subtotal_amount": float(totals['subtotal_amount']),
        "cat_tax_id": str(first_invoice.get("iva_cat_taxes_id")) if first_invoice.get("iva_cat_taxes_id") else None,
        "tax_amount": float(totals['tax_amount']),
        "financial_expense": 0,
        "retention": 0,
        "reference_bankfeed": config['reference_bankfeed'],
        "bank_account": config['bank_account'],
        "proof_retention": False,
        "proof_payment": False,
        "proof_extra": False,
        "object_status_id": config['object_status_id'],
        "cat_formapago_sat_id": config['cat_formapago_sat_id'],
        "user_id": config['user_id'],
        "reason_rejection": None,
        "process_date": None,
        "created_at": current_datetime,
        "created_by": config['author'],
        "updated_by": config['author'],
        "updated_at": current_datetime
    }


def _build_payment_record_invoices(payment_record_id, cust_id, batch_invoices, first_invoice, current_datetime, config):
    """Build list of payment record invoice dictionaries."""
    payment_record_invoices = []
    
    for invoice in batch_invoices:
        invoice_total = Decimal(str(invoice.get("total", 0) or 0))
        invoice_tax = Decimal(str(invoice.get("iva_amount", 0) or 0))
        invoice_exchange_rate = invoice.get("exchange_rate", 1.0) or 1.0
        conversion_type_id = CatConversionType.SIN_CAMBIOS.value
        
        invoice_created_at = _get_invoice_created_at(invoice, current_datetime)
        
        payment_record_invoice = {
            "payment_record_invoice_id": str(uuid7()),
            "payment_record_id": payment_record_id,
            "invoice_id": str(invoice.get("invoice_id")),
            "customer_id": str(cust_id),
            "company_id": str(first_invoice.get("company_id")),
            "subsidiary_id": str(first_invoice.get("subsidiary_id")),
            "payment_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "payment_invoice_relation_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "amount_related": float(invoice_total),
            "cat_conversion_type_id": conversion_type_id,
            "exchange_rate": float(invoice_exchange_rate),
            "tax_id": str(first_invoice.get("iva_cat_taxes_id")) if first_invoice.get("iva_cat_taxes_id") else None,
            "reference_bankfeed": config['reference_bankfeed'],
            "cat_moneda_sat_id": str(first_invoice.get("cat_moneda_sat_id")),
            "financial_expense": 0,
            "amount_total": float(invoice_total),
            "amount_tax": float(invoice_tax),
            "amount_retention": 0,
            "created_at": invoice_created_at,
            "created_by": config['author'],
            "updated_at": invoice_created_at,
            "updated_by": config['author']
        }
        payment_record_invoices.append(payment_record_invoice)
    
    return payment_record_invoices


def _get_invoice_created_at(invoice, fallback_datetime):
    """Get invoice created_at from invoice date or use fallback."""
    invoice_date = invoice.get('date_invoice')
    
    if invoice_date:
        if not isinstance(invoice_date, (pendulum.DateTime, pendulum.Date)):
            invoice_date = pendulum.instance(invoice_date, tz=TZ)
        if isinstance(invoice_date, pendulum.Date) and not isinstance(invoice_date, pendulum.DateTime):
            invoice_date = pendulum.datetime(invoice_date.year, invoice_date.month, invoice_date.day, tz=TZ)
        return invoice_date.in_timezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    
    return fallback_datetime


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Create payment records with 1-2 random invoices each')
    parser.add_argument('customer_id', help='Customer ID')
    parser.add_argument('--reference', '-r', dest='reference_bankfeed', help='Bank reference')
    parser.add_argument('--account', '-a', dest='bank_account', help='Bank account')
    parser.add_argument('--months', '-m', type=int, default=3, help='Months (default: 3)')
    
    args = parser.parse_args()
    
    logger.info(f"\n{'='*80}")
    logger.info("🏦 Payment Record Creator Script")
    logger.info(f"{'='*80}\n")
    
    create_payment_record(
        customer_id=args.customer_id,
        reference_bankfeed=args.reference_bankfeed,
        bank_account=args.bank_account,
        months=args.months
    )
