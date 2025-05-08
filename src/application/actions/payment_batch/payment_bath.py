
from decimal import Decimal, InvalidOperation
import logging
import re

from result import Err, Ok
from application.actions.custom_action import register_action
from domain.repositories.customer.customers import CustomerRepository
from domain.repositories.invoice.invoice_repository import InvoiceBalanceRepository
from domain.utils.response_message import ErrorMessage, OkMessage
from infrastructure.session_manager import SessionManager

logger = logging.getLogger(__name__)

@register_action("billing-collect.payment-batch-validate.in")
def payment_batch_validate(data, context):
    '''
    Evento de carga y validación de datos en Pagos batch
    '''
    try:
        logger.info(f"# 1.- Datos de entrada payment_batch_validate: -> {data}")
        logger.info(f"# Inicia el método de validación de Pagos Batch")

        _error = basic_validation(data)
        if basic_validation(data):
             logger.error(f"# Validación de Campos nulos: {_error}")
             return Err(str(_error))
        
        '''Se valida que el monto de pago es igual o menor a la suma de los montos relacionados '''
        payment_amount = Decimal(data.get("payment",[{"amount": 0}])["amount"])

        payment_invoice_amount_total = sum(
                Decimal(item.get("related_amount", 0)) for item in data.get("payment_invoice")       
        )

        if payment_invoice_amount_total > payment_amount:
            logger.error(f"# Monto a relacionar excede el pago [Relación: {payment_invoice_amount_total} --> Pago: {payment_amount}]")
            return Err(f"{[ErrorMessage.INCOM_AMOUNT_EXCEED_PAYMENT.value]}")

        with SessionManager() as session_manager:
            customer_data = {"short_name": data["payment"]["client_name"], "rfc": data["payment"]["rfc"]}
            invoices = []
            customer_error, customer_info = validate_customer(customer_data, session_manager)
            if customer_error:
                logger.error(f"# Error en la validación del cliente {customer_error}")
            
            for item_invoice in data.get("payment_invoice"):
                exist_invoice = exist_invoice_folio(item_invoice.get("formatted_folio"), 
                                                    customer_info[0].get("customer_id"), 
                                                    session_manager)
                
                if exist_invoice_folio:
                    invoices.append({
                        "formatted_folio":exist_invoice[0].formatted_folio,
                        "total": str(exist_invoice[0].total),
                        "date_invoice": str(exist_invoice[0].date_invoice),
                        "contract_name": exist_invoice[0].contract_name,
                        "balance": str(exist_invoice[0].balance)
                        }
                    )

                    company_name = exist_invoice[0].company_name
                else:
                    invoices.append({
                        "formatted_folio": item_invoice.get("formatted_folio"),
                        "message": ErrorMessage.INVOICE_NO_FOUND.value}
                    )

            result = {
                "payment": {
                "customer_name": customer_info[0].get("customer_name"),
                "company_name": company_name
                },
                "invoice": invoices
            }

        return Ok( {"message": OkMessage.SUCCESSFUL_OPERATION.value, "result": result})
    except Exception as e:
        logger.debug(f"# Error: {e}")
        return Err(e)
    
def validate_decimal(value, field_name):
    '''
    Valida los datos de str a Decimal
    '''
    try:
        Decimal(str(value))
    except (InvalidOperation, ValueError):
        return f"El campo {field_name} no es un número válido (Decimal)."
    return None

def validate_date(value, field_name):
    '''
    Valida el formato de fecha dd/mm/yyyy
    '''
    regex_date = r"^\d{2}/\d{2}/\d{4}$"
    if not re.match(regex_date, str(value)):
        return f"El campo {field_name} debe tener el formato dd/mm/yyyy."
    return None

def basic_validation(data):
    '''
    Valida datos Nulos, Decimal, RFC, Fecha y Monto para batch payment
    ''' 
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

@register_action("billing-collect.payment-batch-application.in")
def payment_batch_application(data, context):
    try:
        logger.info(f"# Inicia Aplicación Pagos batch: {data}")

        # Validación del Cliente 
        '''
        validar si existe el cliente
        validar si el rfc pertenece al cliente
        '''
        customer_data = {"short_name": data["payment"]["client_name"], "rfc": data["payment"]["rfc"]}
        error, customer = validate_customer(customer_data)
        if error:
            logger.error(f"# Error del cliente: {e}")
            return Err(e)
        
        # Validación del Pago
        '''
        Existe el Pago
        Existe el Concepto
        Existe la Moneda
        Existe la Forma de Pago
        Existe el Pago
        '''

        # Validación de la Factura
        '''
        Existe la factura
        Parcialidad No
            La factura es el mismo Cliente
        Parcialidad Si
            Validar si el Cliente comparte el RFC 
        '''

    except Exception as e: 
        logger.error(f"# Error en payment_batch_application: {e}")

def validate_customer(data, session_manager):
    '''
    Valida que exista el cliente por short_name y retorna el cliente con sus RFC'S
    '''
    try: 
        customer_repository = CustomerRepository(session_manager)
        exist_customer_id = customer_repository.exist_customer_by_short_name(data.get("short_name").upper())

        if exist_customer_id: 
            customer_info = customer_repository.get_customers_with_rfc([str(exist_customer_id)])
            customer = customer_repository.get_customer_by_id(exist_customer_id)
            customer_info[0]["customer_name"] =  customer.name
            return None, customer_info
        else:
            logger.error(f'# Cliente no encontrado short_name: {data.get("short_name")}')
            return (f"# Cliente no encontrado short_name: {data.get('short_name')}"), None     
           
    except Exception as e:
        logger.error(f"# Error al validar el cliente: {e}")
        return e, None
    

def exist_invoice_folio(folio, customer_id, session_manager):
    try:
        logger.debug(f"# Validación si existe la factura Folio: {folio}")
        invoice_repository = InvoiceBalanceRepository(session_manager)

        data_invoice = invoice_repository.get_invoice_by_folio_customer({"folio":folio, "customer_id": customer_id})

        return data_invoice
    except Exception as e:
        logger.error(f"# ")
        return e