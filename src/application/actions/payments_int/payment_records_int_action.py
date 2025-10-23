import json
import logging
from decimal import Decimal
from result import Ok, Err
from application.actions.custom_action import register_action
from domain.utils.serialization import make_serializable
from domain.repositories.external.external_user_customers_repository import ExternalUserCustomersRepository
from domain.repositories.payments.payment_record import PaymentRecordRepository
from domain.repositories.payments.payment_record_repository import PaymentRecord     
from infrastructure.session_manager import SessionManager


logger = logging.getLogger(__name__)


CUSTOMER_ID_REQUIRED_ERROR = "customer_id is required"


def decimal_default(obj):
    if isinstance(obj, Decimal):
        return float(obj)
    raise TypeError


@register_action("billing-collect.customers.list.in")
def get_customers_by_user_event(data, context):
    try:
        repository = ExternalUserCustomersRepository()
        
        customers_data = repository.scan()

        logger.info(f"Retrieved {len(customers_data)} customers")
        return Ok(json.loads(json.dumps(customers_data, default=decimal_default)))
    except Exception as e:
        logger.error(f"Error retrieving customers: {e}")
        return Err(f"Error retrieving customers: {str(e)}")


@register_action("billing-collect.payment-records.get.in")
def get_payment_records_event(data, context):
    try:
        customer_id = data.get("customer_id")
        if not customer_id:
            return Err(CUSTOMER_ID_REQUIRED_ERROR)

        with SessionManager() as session_manager:
            payment_repository = PaymentRecordRepository(session_manager)
            payment_records = payment_repository.list_payment_records_by_customer_id(customer_id)

        logger.info(f"Retrieved {len(payment_records)} payment records")

        response_data = {"payment_records": payment_records}
        return Ok(json.loads(json.dumps(response_data, default=decimal_default)))
    except Exception as e:
        logger.error(f"Error retrieving payment records: {e}")
        return Err(f"Error retrieving payment records: {str(e)}")


@register_action("billing-collect.payment-records.paginated.in")
def get_payment_records_paginated_event(data, context):
    try:
        customer_id = data.get("customer_id")
        if not customer_id:
            return Err(CUSTOMER_ID_REQUIRED_ERROR)
        
        page = data.get("page", 1)
        max_rows = data.get("max_rows", 25)
        prioritize = data.get("prioritize", "latest")

        with SessionManager() as session_manager:
            payment_repository = PaymentRecordRepository(session_manager)
            payment_records, total_count, next_cursor = payment_repository.paginate(
                customer_id=customer_id,
                page=page,
                max_rows=max_rows,
                prioritize=prioritize
            )

        logger.info(f"Retrieved {len(payment_records)} of {total_count} payment records")

        response_data = {
            "payment_records": payment_records,
            "total_count": total_count,
            "page": page,
            "max_rows": max_rows,
            "has_next": next_cursor is not None
        }

        return Ok(json.loads(json.dumps(response_data, default=decimal_default)))
    except Exception as e:
        logger.error(f"Error retrieving paginated payment records: {e}")
        return Err(f"Error retrieving paginated payment records: {str(e)}")


@register_action("billing-collect.payment-records.stats.in")
def get_payment_records_stats_event(data, context):
    try:
        customer_id = data.get("customer_id")
        if not customer_id:
            return Err(CUSTOMER_ID_REQUIRED_ERROR)

        with SessionManager() as session_manager:
            payment_repository = PaymentRecordRepository(session_manager)
            payment_records = payment_repository.list_payment_records_by_customer_id(customer_id)
        
        total_records = len(payment_records)
        total_amount = 0
        pagada_count = validacion_count = rechazado_count = pendiente_pago_count = 0
        pagada_total = validacion_total = rechazado_total = pendiente_pago_total = 0
        
        for record in payment_records:
            amount = record.get('total_amount', 0)
            amount_float = float(amount) if isinstance(amount, (int, float, Decimal)) else 0
            total_amount += amount_float
            
            status = record.get('invoice_status', '').upper()
            
            if status == 'PAGADA':
                pagada_count += 1
                pagada_total += amount_float
            elif status == 'VALIDACION':
                validacion_count += 1
                validacion_total += amount_float
            elif status == 'RECHAZADO':
                rechazado_count += 1
                rechazado_total += amount_float
            elif status == 'PENDIENTE DE PAGO':
                pendiente_pago_count += 1
                pendiente_pago_total += amount_float
        
        logger.info(f"Retrieved statistics for customer {customer_id}: {total_records} total records")

        stats = {
            "total": {
                "count": total_records,
                "total": round(total_amount, 2),
                "percentage": 100.0
            },
            "pagada": {
                "count": pagada_count,
                "total": round(pagada_total, 2),
                "percentage": round((pagada_count / total_records * 100) if total_records > 0 else 0, 2)
            },
            "validacion": {
                "count": validacion_count,
                "total": round(validacion_total, 2),
                "percentage": round((validacion_count / total_records * 100) if total_records > 0 else 0, 2)
            },
            "rechazado": {
                "count": rechazado_count,
                "total": round(rechazado_total, 2),
                "percentage": round((rechazado_count / total_records * 100) if total_records > 0 else 0, 2)
            },
            "pendiente": {
                "count": pendiente_pago_count,
                "total": round(pendiente_pago_total, 2),
                "percentage": round((pendiente_pago_count / total_records * 100) if total_records > 0 else 0, 2)
            }
        }

        response_data = {"stats": stats}
        return Ok(make_serializable(response_data))

    except Exception as e:
        logger.error(f"Error retrieving payment records statistics: {e}")
        return Err(f"Error retrieving payment records statistics: {str(e)}")
    