
from decimal import Decimal, InvalidOperation
import logging
import re

from result import Err, Ok
from application.actions.custom_action import register_action
from domain.utils.response_message import ErrorMessage, OkMessage

logger = logging.getLogger(__name__)

@register_action("billing-collect.payment-batch-validate.in")
def payment_batch_validate(data, context):
    try:
        logger.info(f"# 1.- Datos de entrada payment_batch_validate: -> {data}")
        logger.info(f"# Inicia el método de validación de Pagos Batch")

        _error = basic_validation(data)
        if basic_validation(data):
             logger.error(f"# Validación de Campos nulos: {_error}")
             return Err(str(_error))
        
        # Se valida que el monto de pago es igual o menor a la suma de los montos relacionados 
        payment_amount = Decimal(data.get("payment",[{"amount": 0}])["amount"])

        payment_invoice_amount_total = sum(
                Decimal(item.get("related_amount", 0)) for item in data.get("payment_invoice")       
        )

        if payment_invoice_amount_total > payment_amount:
            logger.error(f"# Monto a relacionar excede el pago [Relación: {payment_invoice_amount_total} --> Pago: {payment_amount}]")
            return Err(f"{[ErrorMessage.INCOM_AMOUNT_EXCEED_PAYMENT.value]}")
        
        return Ok(OkMessage.SUCCESSFUL_OPERATION.value)
    except Exception as e:
        logger.debug(f"# Error: {e}")
        return Err(e)
    
def validate_decimal(value, field_name):
    try:
        Decimal(str(value))
    except (InvalidOperation, ValueError):
        return f"El campo {field_name} no es un número válido (Decimal)."
    return None

def validate_date(value, field_name):
    regex_date = r"^\d{2}/\d{2}/\d{4}$"
    if not re.match(regex_date, str(value)):
        return f"El campo {field_name} debe tener el formato dd/mm/yyyy."
    return None

def basic_validation(data):
    errores = []

    required_fields = {
        "payment": [
            "client_name", "payment_date", "concept_name", "amount", "bank_account",
            "reference", "bank_link", "serial_number", "rfc", "moneda", "formapago",
            "institution_name", "description", "financial_expense"
        ],
        "payment_invoice": [
            "formatted_folio", "related_amount", "exchange_rate", "num_parcialidad"
        ]
    }

    decimal_fields = {
        "payment": ["amount"],
        "payment_invoice": ["related_amount", "exchange_rate"]
    }

    payment = data.get("payment")
    if not payment:
        return ["Falta el campo 'payment' completo."]

    for field in required_fields["payment"]:
        valor = payment.get(field)
        if valor in [None, "", []]:
            errores.append(f"Falta o está vacío el campo obligatorio: payment.{field}")
        elif field in decimal_fields["payment"]:
            error = validate_decimal(valor, f"payment.{field}")
            if error:
                errores.append(error)
        elif field == "payment_date":
            error = validate_date(valor, "payment.payment_date")
            if error:
                errores.append(error)
        elif field == "rfc":
            if len(str(valor)) != 13:
                logger.error(f"# El campo payment.rfc debe tener exactamente 13 caracteres")
                errores.append(f"El campo payment.rfc debe tener exactamente 13 caracteres.")
            

    invoices = data.get("payment_invoice", [])
    if not isinstance(invoices, list) or not invoices:
        errores.append("Falta el campo 'payment_invoice' o está vacío.")
    else:
        for i, factura in enumerate(invoices):
            for field in required_fields["payment_invoice"]:
                valor = factura.get(field)
                if valor in [None, ""]:
                    errores.append(f"Falta o está vacío el campo: payment_invoice[{i}].{field}")
                elif field in decimal_fields["payment_invoice"]:
                    error = validate_decimal(valor, f"payment_invoice[{i}].{field}")
                    if error:
                        errores.append(error)

    if errores:
        return errores
    return []