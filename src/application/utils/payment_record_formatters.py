from utils.string_utils import human_join, format_currency, format_datetime

def format_payment_records_for_notification(payment_records: list) -> None:
    for record in payment_records:
        _format_customer_name(record)
        _format_folios(record)
        _format_total_amount(record)
        _format_created_at(record)


def _format_customer_name(record: dict) -> None:
    customer_name = record.get('customer_short_name') or record.get('customer_name', 'N/A')
    record['customer_name'] = customer_name


def _format_folios(record: dict) -> None:
    invoices = record.get('invoices', [])
    folios_list = [
        invoice.get('formatted_folio', '') 
        for invoice in invoices 
        if invoice.get('formatted_folio', '')
    ]
    record['folios'] = human_join(folios_list)


def _format_total_amount(record: dict) -> None:
    if 'total_amount' in record:
        record['total_amount'] = format_currency(record['total_amount'])


def _format_created_at(record: dict) -> None:
    if record.get('created_at'):
        record['created_at'] = format_datetime(record['created_at'])
