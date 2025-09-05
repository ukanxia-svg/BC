from collections import defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation
import logging
import re

import pendulum
from result import Err, Ok
from application.actions.custom_action import register_action
from application.actions.payments.payments_action import create_relationship_payment_invoice
from application.events_manager import DOMAIN_EVENTS
from domain.entities.catalogs.cat_banking_institutions import CatBankingInstitution
from domain.entities.catalogs.cat_concept_payment import ConceptPayment
from domain.entities.catalogs.cat_conversion_type import cat_conversion_type
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.companies.company import Company
from domain.entities.invoice.invoices import Invoices
from domain.entities.models import PaymentInvoice
from domain.entities.payments.bank_deposit import BankDeposit
from domain.entities.payments.payments import Payment
from domain.repositories.base_repository import BaseRepository
from domain.repositories.companies.company import CompanyRepository
from domain.repositories.customer.customers import CustomerRepository
from domain.repositories.invoice.invoice_repository import InvoiceBalanceRepository, InvoiceRepository
from domain.repositories.payments.payments import BankDepositRepository, CatTaxesRepository, PaymentRepository, RelationshipPaymentInvoiceRepository
from domain.utils.constants import APPLICATION_PAYMENT_OUT, TZ, Subsidiaries
from domain.utils.response_message import ErrorMessage, OkMessage
from domain.utils.status_enums import PagosCopan
from infrastructure.session_manager import SessionManager
from uuid_extensions import uuid7


logger = logging.getLogger(__name__)

@register_action("billing-collect.payment-batch.validate.in")
def payment_batch_validate(data, context):
    '''
    Evento de carga y validación de datos en Pagos batch
    '''
    try:
        logger.info(f"# Validación de pagos batch, archivo: {data['batch_file_name']}")
        logger.info(f"# 1.- Datos de entrada payment_batch_validate: -> {data}")
        logger.debug(f"# Inicia el método de validación de Pagos Batch")

        _error = basic_validation(data)
        if _error:
            logger.error(f"# Validación de Campos nulos: {_error}")
            return Err(str(_error))

        subsidiary = context.get("subsidiary")
        logger.debug(f"# Validación de Subsidiaria: {subsidiary}")
        if  subsidiary in ['*', None]:
            logger.error(f"# No se encontró la Subsidiaria: {context.get('subsidiary', None)}")
            return Err(str([build_error_group(
                ErrorMessage.SUBSIDIARY_NOT_FOUND.value,
                "context.subsidiary",
                [subsidiary]
            )]))

        '''
        Detección de parcialidades
        '''
        partials_switch = False
        partials_data = get_partial_payments(data)
        if len(partials_data) > 0 and not 'error_key' in partials_data[0]:
            partials_switch = True
        elif 'error_key' in partials_data:
            return Err(str(partials_data))

        with SessionManager() as session_manager:
            if partials_switch:
                logger.info(f"# Se detectaron pagos parciales: {partials_data}")    
                filled_partials_data = []
                filled_partials_data_errs = []
                for partial_payment in partials_data:
                    filled_partial_payment = fill_partials_data(partial_payment, subsidiary, session_manager)
                    if filled_partial_payment.get('error', False):
                        logger.error(f"# Error en la validación de los pagos parciales: {filled_partial_payment['data']}")
                        filled_partials_data_errs.extend(filled_partial_payment['data'])
                    else:
                        filled_partials_data.append(filled_partial_payment['data'])
                if filled_partials_data_errs:
                    logger.error(f"# Error en la validación de los pagos parciales: {filled_partials_data_errs}")
                    return Err(str(filled_partials_data_errs))

                logger.info(f"# Datos de la parcialidad: {filled_partials_data}")
            '''
            Termina validación de pagos parciales
            '''

            customer_data = {"short_name": data["payment"]["client_name"], "rfc": data["payment"]["rfc_customer"]}
            invoices = []
            customer_error, customer_info = validate_customer(customer_data, session_manager)
            if customer_error:
                logger.error(f"# Error en la validación del cliente {customer_error}")
                return Err(str([customer_error]))

            exist_company = validate_company (data["payment_invoice"][0]["rfc_factura"], session_manager)
            if 'error_key' in exist_company:
                logger.error(f"# Error en la compañia: {exist_company}")
                return Err(str([exist_company]))

            valid_payment = validate_payment(data["payment"], session_manager)
            if isinstance(valid_payment, list):
                logger.error(f"# Errores en datos del Pago: {valid_payment}")
                return Err(str(valid_payment))

            if partials_switch: 
                _error_partial = validate_partials_info(filled_partials_data, customer_info, exist_company)
                _invoices = []
                result = []
                if _error_partial:
                    return Err(str(_error_partial))
                else:
                    payment_invoice_amount_total = 0
                    for item_payment in filled_partials_data:
                        conversion_type_exist = False
                        invoices = item_payment.get("payment_invoice", [])
                        payment = item_payment.get("payment")
                        _invoices = []
                        if payment["moneda"] != invoices[0]['moneda']:
                            data_exchange = {"currency_payment_name": payment["moneda"],
                            "currency_invoice_name": invoices[0]["moneda"]}
                            conversion_type = validate_exchange_rate(session_manager, data_exchange)

                            if conversion_type.get('error', False):
                                return Err(str([build_error_group(
                                    conversion_type['data'],
                                    'payment.reference',
                                    [payment['reference']]
                                )]))

                            conversion_type_exist = True 
                        payment_total_amount = 0
                        for item_invoice in invoices:
                            _invoices.append({
                                    "formatted_folio":item_invoice.get('formatted_folio'),
                                    "total": str(item_invoice.get('total')),
                                    "date_invoice": str(item_invoice.get('date_invoice')),
                                    "contract_name": item_invoice.get('contract_name'),
                                    "balance": str(item_invoice.get('balance')),
                                    "moneda": str(item_invoice.get('moneda')),
                                    "related_amount": str(item_invoice.get('related_amount')),
                                    }
                                )     

                            if conversion_type_exist:                                                        
                                match conversion_type['data'][0].operation:
                                    case "*":
                                        related_amount_invoice = Decimal(
                                            item_invoice.get("related_amount")
                                        ) * Decimal(item_invoice.get("exchange_rate"))
                                    case '/': 
                                        related_amount_invoice = Decimal(item_invoice.get("related_amount")) / Decimal(item_invoice.get("exchange_rate")) 

                                payment_invoice_amount_total += related_amount_invoice 
                                payment_total_amount += related_amount_invoice                                 

                            else: 
                                payment_invoice_amount_total += Decimal(item_invoice.get('related_amount'))

                        payment['amount'] = str(payment_total_amount) if payment_total_amount > 0 else payment['amount']

                        result.append({
                            "payment": payment,
                            "payment_invoice": _invoices,
                        })

                    payment_amount = Decimal(data['payment']['amount'])                        
                    if payment_invoice_amount_total > payment_amount:
                        logger.error(f"# Monto a relacionar excede el pago [Relación: {payment_invoice_amount_total} --> Pago: {payment_amount}]")
                        return Err(str([build_error_group(
                            ErrorMessage.INCOM_AMOUNT_EXCEED_PAYMENT.value,
                            'payment.reference',
                            [f"PAYMENT-TOTAL_{payment_invoice_amount_total}", f"PAYMENT-AMOUNT_{payment_amount}"]
                        )]))
            else:
                payment_invoice_amount_total = 0
                invoice_errs = []
                for item_invoice in data.get("payment_invoice"):

                    exist_invoice = exist_invoice_folio(item_invoice.get("formatted_folio"), 
                                                        customer_info[0].get("customer_id"), 
                                                        context.get("subsidiary"),
                                                        session_manager)

                    if exist_invoice:
                        invoices.append({
                            "formatted_folio":exist_invoice[0].formatted_folio,
                            "total": str(exist_invoice[0].total),
                            "date_invoice": str(exist_invoice[0].date_invoice),
                            "contract_name": exist_invoice[0].contract_name,
                            "balance": str(exist_invoice[0].balance),
                            "c_moneda": str(exist_invoice[0].c_moneda),
                            "society": str(exist_invoice[0].society),
                            "customer_id": str(exist_invoice[0].customer_id)
                            }
                        )

                    else:
                        invoice_errs.append(item_invoice['formatted_folio'])

                if invoice_errs:
                    return Err(str([build_error_group(
                        ErrorMessage.INVOICE_NO_FOUND.value,
                        'invoice.formatted_folio',
                        invoice_errs
                    )]))

                # invoices = [
                #         result for item in data.get("payment_invoice", [])
                #         if (item_invoice.get("formatted_folio"), 
                #             customer_info[0].get("customer_id"), 
                #             context.get("subsidiary"),
                #             session_manager
                #         )]

                error_invoice = validate_invoice(invoices,exist_company.society,customer_info[0].get("customer_id"))
                if error_invoice:
                    return Err(str([build_error_group(
                        error_invoice,
                        'payment.reference',
                        [data['payment']['reference']]
                    )]))

                payment_amount = Decimal(data.get("payment",[{"amount": 0}])["amount"])

                if data["payment"]["moneda"] != invoices[0]["c_moneda"]:
                    data_exchange = {"currency_payment_name": data["payment"]["moneda"],
                    "currency_invoice_name": invoices[0]["c_moneda"]}
                    conversion_type = validate_exchange_rate(session_manager, data_exchange)
                    if conversion_type.get('error', False):
                        return Err(str([build_error_group(
                                    conversion_type['data'],
                                    'payment.moneda',
                                    [data['payment']['moneda']]
                        )]))

                    for item_invoice in data.get("payment_invoice"):       
                        match conversion_type['data'][0].operation:
                            case "*":
                                related_amount_invoice = Decimal(
                                    item_invoice.get("related_amount")
                                ) * Decimal(item_invoice.get("exchange_rate"))
                            case '/': 
                                related_amount_invoice = Decimal(item_invoice.get("related_amount")) / Decimal(item_invoice.get("exchange_rate")) 

                        payment_invoice_amount_total += related_amount_invoice

                    if payment_invoice_amount_total > payment_amount:
                        logger.error(f"# Monto a relacionar excede el pago [Relación: {payment_invoice_amount_total} --> Pago: {payment_amount}]")
                        return Err(str([build_error_group(
                            ErrorMessage.INCOM_AMOUNT_EXCEED_PAYMENT.value,
                            'payment.amount',
                            [f"PAYMENT-TOTAL_{payment_invoice_amount_total}", f"PAYMENT-AMOUNT_{payment_amount}"]
                        )])) 

                else:                
                    '''Se valida que el monto de pago es igual o menor a la suma de los montos relacionados '''
                    payment_invoice_amount_total = sum(
                            Decimal(item.get("related_amount", 0)) for item in data.get("payment_invoice")       
                    )
                    if payment_invoice_amount_total > payment_amount:
                        logger.error(f"# Monto a relacionar excede el pago [Relación: {payment_invoice_amount_total} --> Pago: {payment_amount}]")
                        return Err(
                            str(
                                [
                                    build_error_group(
                                        ErrorMessage.INCOM_AMOUNT_EXCEED_PAYMENT.value,
                                        "payment.amount",
                                        [
                                            f"PAYMENT-TOTAL_{payment_invoice_amount_total}",
                                            f"PAYMENT-AMOUNT_{payment_amount}",
                                        ],
                                    )
                                ]
                            )
                        )

                result_payment = data.get("payment").copy()
                result_payment["name"] = customer_info[0].get("customer_name")
                result_payment["company_name"] = exist_company.name
                result_invoices = invoices.copy()
                for Index, invoice in enumerate(result_invoices):
                    invoice["customer_name"] = customer_info[0].get("customer_name")
                    invoice["rfc_factura"] = data["payment_invoice"][Index]["rfc_factura"]
                    invoice["num_parcialidad"] = data["payment_invoice"][Index]["num_parcialidad"]
                    invoice["related_amount"] = data["payment_invoice"][Index]["related_amount"]
                    invoice["exchange_rate"] = data["payment_invoice"][Index]["exchange_rate"]
                result = {
                    "payment": result_payment,
                    "payment_invoice": result_invoices,
                }

        return Ok( {"message": OkMessage.SUCCESSFUL_OPERATION.value, "result": result})
    except Exception as e:
        logger.debug(f"# [payment_batch_validate] Error: {e}")
        return Err(str([build_error_group('INTERNAL_ERROR', 'payment.reference', [data['payment']['reference']])]))

@register_action("billing-collect.payment-batch.application.in")
def payment_batch_application(data, context, tools):
    try:
        logger.info(f"# Aplicación de Pagos batch, archivo: {data['batch_file_name']}")
        logger.info(f"#1. Inicia Aplicación Pagos batch: {data}")
        _bank_deposit = ''
        date_applied = ''
        _error = basic_validation(data)
        if _error:
            logger.error(f"# Validación de Campos nulos: {_error}")
            return Err(str(_error))
        

        logger.debug(f"# Validación de Subsidiaria: {context.get('subsidiary')}")
        if  context.get("subsidiary", None) in ['*', None]:
            logger.error(f"# No se encontró la Subsidiaria")
            return Err(str([build_error_group(
                ErrorMessage.SUBSIDIARY_NOT_FOUND.value,
                'payment.reference',
                []
            )]))

        logger.debug(f"# Validación de Fecha Aplicación: {data.get('record_date', None)}")      
        if data.get("record_date", None): 
            date_applied = validate_date(data.get("record_date", None), "record_date")
            if date_applied:
                logger.error(f"#Error en Fecha de Aplicación {date_applied}")
                return Err(str([date_applied]))

        '''
        Detección de pagos parciales
        '''
        partials_data = get_partial_payments(data)
        if len(partials_data) > 0 and 'error_key' in partials_data[0]:
            return Err(str(partials_data))
        if partials_data:
            logger.info("# Se detectaron pagos parciales")
            return apply_partial_payments(data, partials_data, context, tools)

        with SessionManager() as session_manager:

            payment_repository = PaymentRepository(session_manager.session)

            # Validación del Cliente
            '''
            validar si existe el cliente
            validar si el rfc pertenece al cliente
            '''
            customer_data = {"short_name": data["payment"]["client_name"], "rfc": data["payment"]["rfc_customer"]}
            error, customer = validate_customer(customer_data, session_manager)
            if error:
                logger.error(f"# Error del cliente: {error}")
                return Err(str(error))
            
            company = validate_company(data["payment_invoice"][0]["rfc_factura"], session_manager)
            if 'error_key' in company:
                return Err(str([company]))

            # Validación de la Factura
            '''
            Existe la factura
            Parcialidad No
                La factura es el mismo Cliente
            Parcialidad Si
                Validar si el Cliente comparte el RFC 
            '''
            invoices = [
                result for item in data.get("payment_invoice", [])
                if (result := exist_invoice_folio(
                    item.get("formatted_folio"),
                    customer[0].get("customer_id"),
                    context["subsidiary"],
                    session_manager
                ))
            ]
            if len(invoices) == len(data["payment_invoice"]):
                ''' Validamos que las facturas pertenezcan al mismo cliente y compañia'''
                clean_invoice = [dict(row._mapping) for row in invoices[0]]
                invoice_message = validate_invoice(clean_invoice, company.society, customer[0].get("customer_id"))
                if invoice_message:
                    logger.error(f"# Error al validar las facturas: {invoice_message}")
                    return Err(str([build_error_group(
                        invoice_message,
                        'payment.reference',
                        []
                    )]))
            else: 
                found_folios = [inv.formatted_folio for inv in invoices ]
                expected_folios = [inv['formatted_folio'] for inv in data['payment_invoice']]
                not_found_invoices_set = set(expected_folios) - set(found_folios)
                return Err(str([build_error_group(
                    ErrorMessage.INVOICE_NO_FOUND.value,
                    'invoice.formatted_folio',
                    list(not_found_invoices_set)
                )])) 

            # Validación del Pago
            '''
            Existe el Pago
            Existe el Concepto
            Existe la Moneda
            Existe la Forma de Pago
            '''
            reference_bankfeed = data["payment"]["reference"].zfill(10)
            _payment_data =  BaseRepository(Payment, session_manager.session).find_by( 
                                    payment_date=datetime.strptime(data["payment"]["payment_date"], '%d/%m/%Y').date(), 
                                    reference_bankfeed=reference_bankfeed,
                                    company_id=company.company_id)

            excluded_ids = [PagosCopan.CANCELADO.value, PagosCopan.DEPURADO.value, PagosCopan.CANCELADO_POR_OTRO_DOCUMENTO.value]
            payment_data = [item for item in _payment_data if str( item.object_status_id) not in excluded_ids]
            if payment_data:
                logger.error(f"# El pago con Referencia: {data['payment']['reference']} ya existe")
                return Err(str([build_error_group(
                    ErrorMessage.PAYMENT_EXIST.value,
                    'payment.reference',
                    [data['payment']['reference']]
                )]))
            else: 
                '''Se genera las validaciones y objetos para el nuevo pago'''
                new_payment = validate_payment(data["payment"], session_manager)
                if isinstance(new_payment, list):
                    logger.error(f"# Errores en datos del Pago: {new_payment}")
                    return Err(str(new_payment))

                new_payment["created_by"] = new_payment["created_by"] = context["email"]
                new_payment["created_at"] = new_payment["updated_at"] = pendulum.now(TZ)                
                new_payment["concept"] = new_payment["description"] = data["payment"].get("description", "")
                new_payment["bank_deposit_date"] = new_payment["payment_date"] = datetime.strptime(data["payment"]["payment_date"], '%d/%m/%Y').date()
                new_payment["customer_id"] = customer[0].get("customer_id")
                new_payment["company_id"] =  company.company_id
                new_payment["bank_account"] = data["payment"]["bank_account"]
                new_payment["bank_link"] = data["payment"]["bank_link"]
                new_payment["serial_number"] = data["payment"]["serial_number"]
                new_payment["total_amount"] = data["payment"]["amount"]
                new_payment["reference_bankfeed"] = data["payment"]["reference"]
                new_payment["financial_expense"] = data["payment"].get("financial_expense", "0")
                new_payment["subsidiary_id"] = invoices[0][0].subsidiary_id
                new_payment["cat_tax_id"] = invoices[0][0].iva_cat_taxes_id

                _payment, _bank_deposit = create_payment(new_payment, session_manager)
                bank_deposit_id = _bank_deposit.bank_deposit_id

                data_fill = {
                        "payments": _payment,
                        "invoices": invoices,
                        "created_by": context.get('email', None),
                        "payment_invoice_relation_date": data.get("record_date") if data.get("record_date", None) else data["payment"]["payment_date"],
                        "invoice_related": data.get("payment_invoice")
                }                                  
                new_data = fill_data_relationship(session_manager, data_fill)

        try:
            logger.info(f"# Aplicacion de pago {new_data}")
            session_manager = SessionManager()
            result =  create_relationship_payment_invoice(new_data, context, session_manager)
            session_manager.session.close()

            if isinstance(result, Err):
                with SessionManager() as session_manager:
                    logger.error(f"# Error en la Aplicación Pago Factura {result}")
                    logger.info(f" Se Elimina el Pago Registrado en la Aplicación Bank_deposit_id: {str(bank_deposit_id)}")
                    payment_invoice_repo = RelationshipPaymentInvoiceRepository(session_manager.session)
                    invoice_repo = InvoiceRepository(Invoices, session_manager)
                    relationships = payment_invoice_repo.get_all_relationships_payment_id(payment_id=new_data['payments_list'][0]['payment_id'])
                    if relationships:
                        for rel_payment_invoice in relationships:
                            new_invoice_balance = payment_invoice_repo.calc_invoice_balance_on_payment_disapply(rel_payment_invoice.payment_invoice_id)
                            logger.debug(
                                f"payment batch: desaplicacion de pago: invoice_balance: {new_invoice_balance}"
                            )
                            invoice_repo.update_balance_column(
                                rel_payment_invoice.invoice_id, new_invoice_balance
                            )
                            payment_invoice_repo.payment_invoice_delete(payment_invoice_id=rel_payment_invoice.payment_invoice_id)
                    session_manager.session.flush()

                with SessionManager() as session_manager:
                    repository_payment = BaseRepository(Payment, session_manager.session)
                    repository_payment.delete_by(bank_deposit_id=bank_deposit_id)

                    repository_bank_deposit = BaseRepository(BankDeposit, session_manager.session)
                    repository_bank_deposit.delete_by(bank_deposit_id=bank_deposit_id)
                    logger.debug("se completo la limpieza de aplicaciones debido a errores, recopilando informacion")
                    return Err(str([build_error_group(
                        'PAYMENT_APPLICATION_ERROR',
                        'payment.reference',
                        [data['payment']['reference'], result.err_value]
                    )]))
                
            else:
                filtered_domain_event = [item for item in DOMAIN_EVENTS[context['event']] if item['event'] not in [APPLICATION_PAYMENT_OUT]]
                filtered_domain_event.append({
                        "event": "billing-collect.payment-batch-application.create.out",
                        "data": {
                            "bank_deposit_id": str(bank_deposit_id)
                        }
                })
                DOMAIN_EVENTS[context['event']] = filtered_domain_event
                return Ok({"message": OkMessage.SUCCESSFUL_OPERATION.value})

        except Exception as e:
            logger.error(f"# Error en la Aplicación Pago Factura: {e}") 
            return Err(str([build_error_group(
                'PAYMENT_APPLICATION_ERROR',
                'payment.reference',
                [data['payment']['reference'], str(e)]
            )]))

    except Exception as e: 
        logger.error(f"# Error en payment_batch_application: {e}")
        return Err(str([build_error_group(
            'INTERNAL_ERROR',
            'payment.reference',
            [data['payment']['reference']]
        )]))

def apply_partial_payments (data, partials_data, context, tools):
    new_payment_invoice_filled_data = []
    try: 
        with SessionManager() as session_manager:
            filled_partials_data = []
            filled_partials_data_errs = []
            usuario = context["email"]
            
            # pago padre
            # Validación del Cliente 
            '''
            validar si existe el cliente
            validar si el rfc pertenece al cliente
            '''
            customer_data = {"short_name": data["payment"]["client_name"], "rfc": data["payment"]["rfc_customer"]}
            error, customer = validate_customer(customer_data, session_manager)
            if error:
                logger.error(f"# Error del cliente: {error}")
                return Err(str(error))
            
            company = validate_company(data["payment_invoice"][0]["rfc_factura"], session_manager)
            if 'error_key' in company:
                return Err(str([company]))
            
            reference_bankfeed = data["payment"]["reference"].zfill(10)
            _payment_data =  BaseRepository(Payment, session_manager.session).find_by(
                                    payment_date=datetime.strptime(data["payment"]["payment_date"], '%d/%m/%Y').date(), 
                                    reference_bankfeed=reference_bankfeed,
                                    company_id=company.company_id)

            excluded_ids = [PagosCopan.CANCELADO.value, PagosCopan.DEPURADO.value, PagosCopan.CANCELADO_POR_OTRO_DOCUMENTO.value]
            payment_data = [item for item in _payment_data if str( item.object_status_id) not in excluded_ids]
            if payment_data:
                logger.error(f"# El pago con Referencia: {data['payment']['reference']} ya existe")
                return Err(str([build_error_group(
                    ErrorMessage.PAYMENT_EXIST.value,
                    'payment.reference',
                    []
                )]))
            
            validate_parent_payment = validate_payment(data["payment"], session_manager)
            if isinstance(validate_parent_payment, list):
                logger.error(f"# Errores en datos del Pago: {validate_parent_payment}")
                return Err(str(validate_parent_payment))
                        
            for item in partials_data:
                filled_partial_payment = fill_partials_data(item, context["subsidiary"], session_manager)
                if filled_partial_payment.get('error', False):
                    filled_partials_data_errs.append(filled_partial_payment['data'])
                else:
                    filled_partial_payment = filled_partial_payment['data']
                    _error_partial_data = validate_partials_info([filled_partial_payment], customer, company)
                    if _error_partial_data:                         
                        logger.error(f"Error validación de Parcialidades: {_error_partial_data}")
                        return Err(str(_error_partial_data))
                    
                    logger.info(f"# Datos de la parcialidad: {filled_partial_payment}")
                    filled_partials_data.append({'data': filled_partial_payment.get('payment'), 'validated_invoices': filled_partial_payment.get('payment_invoice')})

                if filled_partials_data_errs:
                    logger.error(f"# Error en la validación de los pagos parciales: {filled_partials_data_errs}")
                    return Err(str(filled_partials_data_errs))

            cat_tax_id = filled_partials_data[0]["validated_invoices"][0].get('iva_cat_taxes_id')

            parent_payment = {
                "created_by": usuario,
                "updated_by": usuario,
                "created_at": pendulum.now(TZ),
                "updated_at": pendulum.now(TZ),
                "subsidiary_id": context["subsidiary"] if context.get("subsidiary") else Subsidiaries.NACIONAL.value,
                "company_id": company.company_id,
                "bank_deposit_date": datetime.strptime(data["payment"]["payment_date"], '%d/%m/%Y').date(),
                "payment_date": datetime.strptime(data["payment"]["payment_date"], '%d/%m/%Y').date(),
                "total_amount": Decimal(data["payment"]["amount"]),
                "balance": Decimal(data["payment"]["amount"]),
                "financial_expense": data["payment"].get("financial_expense", '0'),
                "description": data["payment"].get("description", ""),
                "bank_account": data["payment"]["bank_account"],
                "bank_link": data["payment"]["bank_link"],
                "reference_bankfeed": data["payment"]["reference"],                
                "cat_tax_id": cat_tax_id,
            }

            '''Se añaden los id's de los catálogos'''
            parent_payment = {**validate_parent_payment, **parent_payment}

            payment, bank_deposit = create_payment(parent_payment, session_manager)
            bank_deposit_id = bank_deposit.bank_deposit_id

            for item in filled_partials_data:
                new_payment = {}
                filled_partial_payment = item['data']
                invoices = item['validated_invoices']
                    
                new_payment["created_by"] = new_payment["created_by"] = usuario
                new_payment["created_at"] = new_payment["updated_at"] = pendulum.now(TZ)                
                new_payment["concept"] = new_payment["description"] = filled_partial_payment.get("description","")
                new_payment["bank_deposit_date"] = new_payment["payment_date"] = datetime.strptime(data["payment"]["payment_date"], '%d/%m/%Y').date()
                new_payment["customer_id"] = filled_partial_payment["customer_id"]
                new_payment["company_id"] =  company.company_id
                new_payment["bank_account"] = filled_partial_payment["bank_account"]
                new_payment["bank_link"] = filled_partial_payment["bank_link"]
                new_payment["serial_number"] = filled_partial_payment["serial_number"]
                new_payment["total_amount"] = filled_partial_payment["amount"]
                new_payment["reference_bankfeed"] = filled_partial_payment["reference"]
                new_payment["financial_expense"] = filled_partial_payment.get("financial_expense","0")
                new_payment["subsidiary_id"] = invoices[0].get("subsidiary_id")
                new_payment["cat_tax_id"] = invoices[0].get("iva_cat_taxes_id")
                new_payment["bank_deposit_id"] = bank_deposit_id

                '''Se añaden los id's de los catálogos'''
                new_payment = {**validate_parent_payment, **new_payment}

                if new_payment["cat_moneda_sat_id"] != invoices[0]["cat_moneda_sat_id"]:
                    filters_exchange = {"currency_payment_id": new_payment["cat_moneda_sat_id"],
                                "currency_invoice_name": invoices[0]["moneda"]}
                    conversion_type = validate_exchange_rate(session_manager, filters_exchange)               
                    if conversion_type.get('error', False):
                        return [build_error_group(
                            conversion_type['data'],
                            'invoice.exchange_rate',
                            [data['payment']['moneda'], invoices[0]['moneda']]
                        )]
                    else:
                        total_payment = 0
                        for item_invoice in invoices:
                            match conversion_type['data'][0].operation:
                                case '*':
                                    related_amount_invoice = Decimal(item_invoice.get("related_amount")) * Decimal(item_invoice.get("exchange_rate"))
                                case '/': 
                                    related_amount_invoice = Decimal(item_invoice.get("related_amount")) / Decimal(item_invoice.get("exchange_rate"))
                            total_payment += related_amount_invoice
                        
                        new_payment["total_amount"] = total_payment

                payment, _ = create_payment({
                    **new_payment,
                    "is_partial": True,
                    }, session_manager)
                
                data_fill = {
                        "payments": payment,
                        "invoices": invoices,
                        "created_by": usuario,
                        "payment_invoice_relation_date": data.get("record_date") if data.get("record_date", None) else data["payment"]["payment_date"],
                        "invoice_related": data.get("payment_invoice")
                }                                  
                new_data = fill_data_relationship(session_manager, data_fill)
                new_payment_invoice_filled_data.append(new_data)
                
        try:
            if not new_payment_invoice_filled_data:
                raise  ErrorMessage.EMPTY_DATA.value
            else:
                ok_results = []
                error_results = []
                
                for new_data in new_payment_invoice_filled_data:
                    logger.info(f"# Aplicación de Pago Parcialidades: {new_data}")
                    session_manager = SessionManager()
                    result = create_relationship_payment_invoice(new_data, context, session_manager)
                    session_manager.session.close()

                    if isinstance(result, Err):
                        error_results.append({
                            'result': result.err_value, 
                            'payment_id': new_data['payments_list'][0]['payment_id'],
                        })
                    else:
                        ok_results.append({
                            'payment_id': new_data['payments_list'][0]['payment_id'],
                        })

                if error_results:
                    invoice_id_to_folio_parcialidad = {}
                    for parcialidad in partials_data:
                        for inv in parcialidad["payment_invoice"]:
                            invoice_id_to_folio_parcialidad[inv["invoice_id"]] = (
                                inv.get("formatted_folio"),
                                inv.get("num_parcialidad")
                            )
                    try: 
                        with SessionManager() as session_manager:
                            logger.error("# Error en la Aplicación Pago Factura")
                            logger.info("# Se eliminan las aplicaciones de parcialidades")
                            for result in ok_results:
                                payment_invoice_repo = RelationshipPaymentInvoiceRepository(session_manager.session)
                                invoice_repo = InvoiceRepository(Invoices, session_manager)
                                relationships = payment_invoice_repo.get_all_relationships_payment_id(payment_id=result['payment_id'])
                                if relationships:
                                    for rel_payment_invoice in relationships:
                                        new_invoice_balance = payment_invoice_repo.calc_invoice_balance_on_payment_disapply(rel_payment_invoice.payment_invoice_id)
                                        logger.debug(
                                            f"payment batch: desaplicacion de pago: invoice_balance: {new_invoice_balance}"
                                        )
                                        invoice_repo.update_balance_column(
                                            rel_payment_invoice.invoice_id, new_invoice_balance
                                        )
                                        payment_invoice_repo.payment_invoice_delete(payment_invoice_id=rel_payment_invoice.payment_invoice_id)
                            session_manager.session.flush()

                        with SessionManager() as session_manager:
                            repository_payment = BaseRepository(Payment, session_manager.session)
                            repository_payment.delete_by(bank_deposit_id=bank_deposit_id)

                            repository_bank_deposit = BaseRepository(BankDeposit, session_manager.session)
                            repository_bank_deposit.delete_by(bank_deposit_id=bank_deposit_id)
                            session_manager.session.commit()
                            logger.debug("se completo la limpieza de aplicaciones debido a errores, recopilando informacion")
                        errors = []
                        for err, new_data in zip(error_results, new_payment_invoice_filled_data):
                            invoice_id = new_data['invoices_list'][0]['invoice_id']
                            formatted_folio, num_parcialidad = invoice_id_to_folio_parcialidad.get(invoice_id, (None, None))
                            errors.append(
                                build_error_group(
                                    "PAYMENT_APPLICATION_ERROR",
                                    "invoice.formatted_folio",
                                    [
                                        err['result'],
                                        f"FORMATTED-FOLIO_{formatted_folio}",
                                        f"PARTIAL_{num_parcialidad}"
                                    ]
                                )
                            )
                        return Err(str(errors))
                    except Exception as ex: 
                        logger.error(f"Ocurrio un error durante la limpieza de datos: {str(ex)}")
                        session_manager.session.rollback()
                        raise
                else:
                    filtered_domain_event = [item for item in DOMAIN_EVENTS[context['event']] if item['event'] not in [APPLICATION_PAYMENT_OUT]]
                    filtered_domain_event.append({
                            "event": "billing-collect.payment-batch-application.create.out",
                            "data": {
                                "bank_deposit_id": str(bank_deposit_id)
                            }
                    })
                    DOMAIN_EVENTS[context['event']] = filtered_domain_event
                    logger.info("# Todas las parcialidades se aplicaron correctamente")
                    return Ok({"message": OkMessage.SUCCESSFUL_OPERATION.value})

        except Exception as e:
            logger.error(f"# Error en la Aplicación Pago Factura: {e}") 
            return Err(str([build_error_group(
                'PAYMENT_APPLICATION_ERROR',
                'payment.reference',
                [data['payment']['reference'], str(e)]
            )]))
        
    except Exception as e:
        logger.error(f"# Error en apply_partial_payments: {e}")
        return Err(str([build_error_group(
            'INTERNAL_ERROR',
            'payment.reference',
            [data['payment']['reference']]
        )]))

def validate_decimal(value, field_name):
    '''
    Valida los datos de str a Decimal
    '''
    try:
        Decimal(str(value))
    except (InvalidOperation, ValueError):
        logger.info(f"El campo {field_name} no es un número válido (Decimal).")
        return build_error_group(
            "INVALID_DECIMAL_VALUE",
            field_name,
            [value]
        )
    return None

def validate_date(value, field_name):
    '''
    Valida el formato de fecha dd/mm/yyyy
    '''
    regex_date = r"^\d{2}/\d{2}/\d{4}$"
    if not re.match(regex_date, str(value)):
        logger.info(f"El campo {field_name} debe tener el formato dd/mm/yyyy.")
        return build_error_group(
            "INVALID_DATE_FORMAT",
            field_name,
            [value]
        )
    
    try:
        datetime.strptime(value, "%d/%m/%Y")
    except ValueError:
        logger.debug(f"El campo {field_name} contiene una fecha inválida.")
        return build_error_group(
            "INVALID_DATE",
            field_name,
            [value]
        )
    
    return None

def basic_validation(data):
    '''
    Valida datos Nulos, Decimal, RFC, Fecha y Monto para batch payment
    ''' 
    errores = []

    required_fields = {
        "payment": [
            "client_name", "payment_date", "concept_name", "amount", "bank_account",
            "reference", "bank_link", "serial_number", "rfc_customer", "moneda", "formapago",
            "institution_name" 
        ],
        "payment_invoice": [
            "formatted_folio", "related_amount", "exchange_rate", "num_parcialidad", "rfc_factura"
        ]
    }

    decimal_fields = {
        "payment": ["amount"],
        "payment_invoice": ["related_amount", "exchange_rate"]
    }

    payment = data.get("payment")
    if not payment:
        logger.debug("Falta el campo 'payment' completo.")
        return [build_error_group(
            "NO_PAYMENT",
            "data.payment",
            []
        )]
    for field in required_fields["payment"]:
        valor = payment.get(field,None)
        if valor in [None, "", []]:
            logger.debug(f"Falta o está vacío el campo obligatorio: payment.{field}")
            errores.append(build_error_group(
                "EMPTY_VALUE",
                f"payment.{field}",
                []
            ))
        elif field in decimal_fields["payment"]:
            error = validate_decimal(valor, f"payment.{field}")
            if error:
                errores.append(error)
        elif field == "payment_date":
            error = validate_date(valor, "payment.payment_date")
            if error:
                errores.append(error)
        elif field == "rfc_customer":
            if len(str(valor)) not in [12,13]:
                logger.error(f"# El campo payment.rfc debe tener entre 12 y 13 caracteres")
                errores.append(build_error_group(
                    ErrorMessage.RFC_INVALID.value,
                    "payment.rfc_customer",
                    [valor]
                ))

    invoices = data.get("payment_invoice", [])
    if not isinstance(invoices, list) or not invoices:
        errores.append(build_error_group(
            "NO_INVOICES",
            "payment_invoice",
            []
        ))
    else:
        for i, factura in enumerate(invoices):
            formatted_folio = factura.get("formatted_folio", i)
            for field in required_fields["payment_invoice"]:
                valor = factura.get(field, None)
                if valor in [None, ""]:
                    logger.info(f"Falta o está vacío el campo: payment_invoice.{formatted_folio}.{field}")
                    errores.append(build_error_group(
                        "EMPTY_VALUE",
                        f"invoice.{field}",
                        [formatted_folio]
                    ))
                elif field in decimal_fields["payment_invoice"]:
                    error = validate_decimal(valor, f"invoice.{field}")
                    if error:
                        errores.append(error)
                elif(field == 'rfc_factura') and len(str(valor)) not in [12,13]:
                    logger.error(f"# El campo payment.rfc debe tener entre 12 y 13 caracteres")
                    errores.append(build_error_group(
                        ErrorMessage.RFC_INVALID.value,
                        "invoice.rfc_factura",
                        [valor]
                    ))

    if errores:
        return errores
    return []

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
                
            if not data.get('rfc') in customer_info[0]['rfcs']:
                logger.error(f"# El RFC {data.get('rfc')} no corresponde al cliente {data.get('short_name').upper()}")
                return build_error_group(
                    ErrorMessage.RFC_INVALID.value,
                    'payment.rfc_customer',
                    [data['rfc']]
                ), None
            
            return None, customer_info
        else:
            logger.error(f'# Cliente no encontrado short_name: {data.get("short_name")}')
            return build_error_group(
                'CUSTOMER_NOT_EXIST',
                'payment.client_name',
                [data['short_name']]
            ), None     
 
    except Exception as e:
        logger.error(f"# Error al validar el cliente: {e}")
        return build_error_group(
            'INTERNAL_ERROR',
            'payment.client_name',
            [data['short_name']]
        ), None

def exist_invoice_folio(folio, customer_id, subsidiary_id, session_manager):
    try:
        logger.debug(f"# Validación si existe la factura Folio: {folio}")
        invoice_repository = InvoiceBalanceRepository(session_manager)

        data_invoice = invoice_repository.get_invoice_by_folio_customer(
            {"folio":folio, "customer_id": customer_id, "subsidiary_id": subsidiary_id}
            )

        if not data_invoice:
            return 

        return data_invoice
    except Exception as e:
        logger.error(f"# Error exist_invoice_folio: {e}")
        return e

def validate_payment(data, session_manager): 
    '''
        Existe el Concepto
        Existe la Moneda
        Existe la Forma de Pago
        Existe el Banco
    '''    
    concept_payment_repository = BaseRepository(ConceptPayment, session_manager.session )
    currency_repository =  BaseRepository(CatMonedaSat, session_manager.session)
    forma_pago_repository =  BaseRepository(CatFormaPagoSat, session_manager.session)
    banking_repository =  BaseRepository(CatBankingInstitution, session_manager.session)
    new_payment = []
    try:
        concept_payment = concept_payment_repository.find_by(short_name=data.get("concept_name"))
        if not concept_payment:
            logger.error(f"# El Concepto de Pago: {data.get('concept_name')} no Existe")
            new_payment.append(build_error_group(
                ErrorMessage.CONCEPT_PAYMENT_NOT_EXIST.value,
                'payment.concept_name',
                [data['concept_name']]
            ))
        
        moneda_sat =  currency_repository.find_by(short_name=data.get("moneda"))
        if not moneda_sat:
            logger.error(f"# La Clave de Moneda: {data.get('moneda')} no Existe")
            new_payment.append(build_error_group(
                ErrorMessage.CURRENCY_NOT_EXIST.value,
                'payment.moneda',
                [data['moneda']]
            ))
        
        _forma_pago_sat =  forma_pago_repository.find_by(short_name=data.get("formapago"))
        ''' Se excluyen las formas sin calve SAT'''
        forma_pago_sat = [item for item in _forma_pago_sat if item.formapago_sat]
        if not forma_pago_sat:
            logger.error(f"# La Forma de Pago: {data.get('formapago')} no Existe")
            new_payment.append(build_error_group(
                ErrorMessage.PAYMENT_METHOD_NOT_EXIST.value,
                'payment.formapago',
                [data['formapago']]
            ))
        
        banking_institution =  banking_repository.find_by(name=data.get("institution_name"))
        if not banking_institution:
            logger.error(f"# La Institución Bancaria: {data.get('institution_name')} no Existe")
            new_payment.append(build_error_group(
                ErrorMessage.BANK_INSTITUTION_NOT_EXIST.value,
                'payment.insitution_name',
                [data['institution_name']]
            ))

        if new_payment:
            return new_payment
            
        new_payment = {
            "cat_concept_payment_id": str(concept_payment[0].cat_concept_payment_id),
            "cat_moneda_sat_id": str(moneda_sat[0].cat_moneda_sat_id),
            "cat_formapago_sat_id": str(forma_pago_sat[0].cat_formapago_sat_id),
            "cat_banking_institution_id": str(banking_institution[0].cat_banking_institution_id)
        }
        
        return new_payment
    except Exception as e:
        logger.error(f"# Error validate_payment: {e}")
        return [build_error_group(
            "INTERNAL_ERROR",
            "payment.reference",
            [data['reference'], str(e)]
        )]

def create_payment(data, session_manager):
    try:
        logger.debug(f"# Creación del nuevo Pago")
        payment_repository =  BankDepositRepository(session_manager)

        bank_deposit = BankDeposit(**data)
        if(not data.get("is_partial", False)):
            bank_deposit.object_status_id = PagosCopan.ASOCIADO.value
            bank_deposit_id = bank_deposit.bank_deposit_id = uuid7()  
            bank_deposit.exchange_type = '0'          
            payment_repository.deposit_add(bank_deposit)
        
        payment = Payment(**data)
        payment.object_status_id = payment.object_status_id = PagosCopan.CANCELADO.value if not data.get('is_partial', False) else PagosCopan.SIN_APLICAR.value
        payment.payment_id = uuid7()
        payment.retention = '0'
        payment.bank_deposit_id = bank_deposit_id if not data.get('is_partial', False) else payment.bank_deposit_id

        tax = CatTaxesRepository(session_manager).get_cat_taxes(payment.cat_tax_id)
        _subtotal_amount = Decimal(payment.total_amount) / (1 + Decimal(tax.tax_number))
        payment.subtotal_amount = round(_subtotal_amount, 2)

        _tax_amount = Decimal(payment.total_amount) - Decimal(payment.subtotal_amount)
        payment.tax_amount = round(_tax_amount, 2)
        payment_repository.deposit_add(payment)

        return payment, bank_deposit

    except Exception as e:
        logger.error(f"# Error al crear el Nuevo Pago {e}")
        raise e

def validate_invoice(invoices, company_society, customer_id):
    try:
        logger.debug(f"# Validación en las facturas")
        company_diff, customers_diff, currency_diff = zip(*set((item_invoice["society"], str(item_invoice["customer_id"]), item_invoice["c_moneda"]) for item_invoice in invoices))
        customers_diff = list(customers_diff)
        company_diff = list(company_diff)
        currency_diff = list(currency_diff)

        if len(customers_diff) > 1:
            logger.error(f"Las Facturas Son de Distintos Clientes")
            return ErrorMessage.CUSTOMERS_DIFFERENT.value
        elif customer_id != customers_diff[0]:
            logger.error(f"# El cliente seleccionado no corresponde al de la factura")
            return ErrorMessage.CUSTOMERS_DIFFERENT.value
        
        if len(company_diff) > 1:
            logger.error(f"Las Facturas Son de Distintas Compañías")
            return ErrorMessage.COMPANY_DIFFERENT.value 
        elif company_society != company_diff[0]:
            logger.error(f"Las Facturas Son de Distintas Compañías")
            return ErrorMessage.COMPANY_DIFFERENT.value
        
        if len(currency_diff)>1:
            logger.error(f"Las facturas son de distintas monedas: {currency_diff}")
            return ErrorMessage.CURRENCY_DIFFERENT.value
        
        return None
    
    except Exception as e:
        logger.error(f"# Error en validate_invoice: {e}")
        return str(e)

def validate_company(rfc, session_manager):
    try:
        logger.debug("# Inicia la validación de la compañia por RFC")
        company_repository= CompanyRepository(Company, session_manager)
        company = company_repository.find_by_rfc(rfc=rfc)

        if company:
            return company        
        else:
            return build_error_group(
                ErrorMessage.COMPANY_NOT_EXIST.value,
                "invoice.rfc_invoice",
                [rfc]
            )

    except Exception as e:
        logger.info(f"# Error validate_company: {e}")
        return e

def fill_data_relationship(session_manager, data_fill):
    try:
        logger.info(f"# Inicia armado de Json Aplicación de Pago-Factura")
        invoices_list = []
        total_related = 0
        
        related_lookup = {item["formatted_folio"]: item for item in data_fill.get("invoice_related", [])}
        exchange_type = False

        for index, item in enumerate(data_fill.get("invoices")):
            if isinstance(item, dict):
                folio = item.get('formatted_folio')
                invoice_id = item.get('invoice_id')
                tax_id = item.get('iva_cat_taxes_id')
                currency_id = item.get('cat_moneda_sat_id')
                currency_name = item.get('moneda')
            else:
                folio = item[0].formatted_folio
                invoice_id = str(item[0].invoice_id)
                tax_id = str(item[0].iva_cat_taxes_id)
                currency_id = str(item[0].cat_moneda_sat_id)
                currency_name = item[0].c_moneda

            related_item = related_lookup.get(folio, {})            

            related_amount_invoice = Decimal(related_item.get("related_amount"))
            
            if str(data_fill.get("payments").cat_moneda_sat_id) != str(currency_id) and index == 0:
                exchange_type =  True
                data_exchange = {"currency_payment_id": data_fill.get("payments").cat_moneda_sat_id,
                "currency_invoice_name": currency_name}
                conversion_type = validate_exchange_rate(session_manager, data_exchange)
                if conversion_type.get('error', False):
                    return [build_error_group(
                        conversion_type['data'],
                        'payment.moneda',
                        [currency_name]
                    )]
                
                conversion_type = conversion_type['data']
                data_exchange = { 
                    "exist_exchange_rate": True,
                    "conversion_operator": conversion_type[0].operation,
                    "conversion_type_id": str(conversion_type[0].cat_conversion_type_id)
                }
                
            if exchange_type:
                match conversion_type[0].operation:
                    case '*':
                        related_amount_invoice = related_amount_invoice * Decimal(related_item.get("exchange_rate"))
                    case '/': 
                        related_amount_invoice = related_amount_invoice / Decimal(related_item.get("exchange_rate"))                  

            invoices_list.append({
                "invoice_id": invoice_id,
                "amount_relate_invoice": related_item.get("related_amount"),
                "exchange_rate": related_item.get("exchange_rate"),
                "tax_id": tax_id,
                "payment_invoice_id": str(uuid7())
            })

            
            total_related += Decimal(related_amount_invoice) 

        new_data_relationship = {
            "created_by": str(data_fill.get("created_by")),
            "currency_id": str(data_fill.get("payments").cat_moneda_sat_id),
            "customer_id": str(data_fill.get("payments").customer_id),
            "company_id": str(data_fill.get("payments").company_id),
            "subsidiary_id": str(data_fill.get("payments").subsidiary_id),
            "payment_invoice_relation_date": str(data_fill.get("payment_invoice_relation_date")),
            "payments_list": [
                {
                    "payment_id": str(data_fill.get("payments").payment_id),
                    "payment_date":  str(data_fill.get("payments").payment_date),
                    "amount_relate_payment": str(round(total_related, 2)),
                    "tax_id": str(data_fill.get("payments").cat_tax_id),
                    "financial_expense": data_fill.get("payments").financial_expense,
                    "retention": str(data_fill.get("payments").retention),
                    "reference_bankfeed": data_fill.get("payments").reference_bankfeed,
                    "payment_invoice_id": str(uuid7()),
                }
            ],
            "invoices_list": invoices_list
        }

        if exchange_type:
            new_data_relationship = {**data_exchange, **new_data_relationship}
        elif data_fill.get('partials_apply'):
            new_data_relationship = {**data_fill.get('data_exchange'), **new_data_relationship}

        return new_data_relationship
    except Exception as e:
        logger.error(f"# Error fill_data_relationship: {e}")
        return None

def get_partial_payments(data):
    invoices = data.get("payment_invoice", [])
    distinct_partial_payment_values = set()
    for item in invoices:
        num_parcialidad = item.get("num_parcialidad", '0')
        if num_parcialidad != '0':
            distinct_partial_payment_values.add(item.get("num_parcialidad"))
    
    if not distinct_partial_payment_values:
        logger.info("BatchPayment: No se detectaron pagos parciales")
        return []
    elif len(distinct_partial_payment_values) == 1:
        logger.error("# BatchPayment: Se detecto una sola parcialidad, se deben colocar al menos dos parcialidades")
        return [build_error_group(
            'PARTIAL_PAYMENTS_ONLY_1_PARTIAL_ERR',
            'payment.reference',
            [data['payment']['reference']]
        )]
    
    payment = data["payment"]
    payment_invoices = data["payment_invoice"]

    

    parcialidades = defaultdict(list)
    for invoice in payment_invoices:
        parcialidades[invoice["num_parcialidad"]].append(invoice)

    resultado = []
    for invoices in parcialidades.items():
        resultado.append({
            "payment": payment.copy(),
            "payment_invoice": invoices[1].copy(),
        })
    return resultado

def fill_partials_data(data, subsidiary_id, session_manager):
    logger.info("# obtención de datos de la base de datos de pagos parciales")
    payment = data.get("payment")
    invoices = data.get("payment_invoice")

    try:
        total_related_amount = sum(Decimal(inv.get("related_amount", 0)) for inv in invoices)
        payment["amount"] = str(total_related_amount)
    except (InvalidOperation, ValueError) as e:
        logger.error(f"# Error al calcular la suma de los montos a relacionar  de las facturas: {e}")
        err_data = []
        for inv in invoices:
            err_data.extend([inv["formatted_folio"], inv['related_amount']]) 
        return {
            'error': True,
            'data': [build_error_group(
            "RELATE_AMOUNT_ERR",
            "invoice.formatted_folio",
            [err_data]
        )]}
    company = validate_company(invoices[0].get("rfc_factura"), session_manager)
    if 'error_key' in company:
        logger.error(f"# Error en la compañia: {company}")
        return { 'error': True, 'data': company }

    payment["company_name"] = company.name
    payment["company_id"] = str(company.company_id)

    customer_data = {}
    validation_errors = []
    customer_folios = {}

    for invoice in invoices:
        customer_repo = CustomerRepository(session_manager)
        customer = customer_repo.get_customer_by_invoice_folio(
            invoice["formatted_folio"]
        )
        if not customer:
            logger.error(f"# No se encontró cliente para la factura {invoice.get('formatted_folio')}")
            validation_errors.append(build_error_group(
                'INVOICE_CUSTOMER_NOT_EXIST',
                'invoice.formated_folio',
                [invoice['formatted_folio']]
            ))
            continue

        customer_data["customer_id"] = str(customer.customer_id) if customer else None
        customer_data["name"] = customer.name if customer else ''
        customer_data["client_name"] = customer.short_name if customer else ''
        payment["name"] = customer_data["name"]
        payment["client_name"] = customer_data["client_name"]

        exist_invoice = exist_invoice_folio(
            invoice.get("formatted_folio"),
            customer_data["customer_id"], 
            subsidiary_id, 
            session_manager
        )
        if not exist_invoice:
            logger.error(f"# La factura {invoice.get('formatted_folio')} no existe")
            validation_errors.append(build_error_group(
                'INVOICE_NOT_FOUND',
                'invoice.formatted_folio',
                [invoice.get('formatted_folio')]
            ))
            continue
        
        cid = str(customer_data['customer_id'])
        if cid not in customer_folios:
            customer_folios[cid] = []
        customer_folios[cid].append(invoice.get("formatted_folio"))

        invoice["total"] = str(exist_invoice[0].total)
        invoice["date_invoice"] = str(exist_invoice[0].date_invoice)
        invoice["contract_name"] = exist_invoice[0].contract_name
        invoice["balance"] = str(exist_invoice[0].balance)
        invoice["moneda"] = str(exist_invoice[0].c_moneda)
        invoice["society"] = str(exist_invoice[0].society)
        invoice["customer_id"] = str(exist_invoice[0].customer_id)
        invoice["rfc"] = str(exist_invoice[0].rfc)
        invoice["iva_cat_taxes_id"] = str(exist_invoice[0].iva_cat_taxes_id)
        invoice["subsidiary_id"] = str(exist_invoice[0].subsidiary_id)
        invoice["invoice_id"] = str(exist_invoice[0].invoice_id)
        invoice["cat_moneda_sat_id"] = str(exist_invoice[0].cat_moneda_sat_id)

    if validation_errors:
        logger.error(f"# existen errores de validacion en pagos parciales: {validation_errors}")
        return {
            'error': True,
            'data': validation_errors
        }

    if len(customer_folios) > 1:
        logger.error(f"# Las facturas de la parcialidad pertenecen a diferentes clientes: {customer_folios}")
        error_details = []
        for cid, folios in customer_folios.items():
            error_details.append({
                'customer': customer_data['client_name'], 
                'invoices': folios
            })
        return {
            'error': True,
            'data': [build_error_group(
                ErrorMessage.CUSTOMERS_DIFFERENT.value,
                'invoice.formatted_folio',
                [error_details]
            )]
        }
    
    payment["customer_id"] = customer_data["customer_id"]
    payment["client_name"] = customer_data["client_name"]

    return {
        'error': False,
        'data': data
    }

def validate_partials_info(partial_data, customer_info, company_info):
    try:
        errores = []
        rfcs_validos = set(customer_info[0].get("rfcs", []))
        society = str(company_info.society)

        for idx, item in enumerate(partial_data):
            invoices = item.get("payment_invoice", [])
            if not invoices:
                continue

            ref_moneda = invoices[0].get("moneda")
            ref_rfc = invoices[0].get("rfc").replace("-", "")
            ref_customer_id = invoices[0].get("customer_id")
            ref_society = invoices[0].get("society")

            for i, invoice in enumerate(invoices):
                if invoice.get("moneda") != ref_moneda:
                    logger.debug(f"Factura: {invoice.get('formatted_folio')}, [Parcialidad {idx + 1}]: moneda inconsistente.")
                    errores.append(build_error_group(
                        ErrorMessage.CURRENCY_DIFFERENT.value,
                        'invoice.formatted_folio',
                        [invoice['moneda'], ref_moneda]
                    ))

                if invoice.get("rfc").replace("-", "") != ref_rfc:
                    logger.debug(f"Factura: {invoice.get('formatted_folio')}, [Parcialidad {idx + 1}]: rfc_factura inconsistente.")
                    errores.append(build_error_group(
                        ErrorMessage.RFC_INVALID.value,
                        'invoice.formatted_folio',
                        [invoice['rfc'], ref_rfc]
                    ))

                if invoice.get("customer_id") != ref_customer_id:
                    logger.debug(f"Factura: {invoice.get('formatted_folio')}, [Parcialidad {idx + 1}]: customer_id inconsistente.")
                    errores.append(build_error_group(
                        ErrorMessage.CUSTOMERS_DIFFERENT.value,
                        'invoice.formatted_folio',
                        [invoice['formatted_folio']]
                    ))

                if invoice.get("society") != ref_society:
                    logger.debug(f"Factura: {invoice.get('formatted_folio')}, [Parcialidad {idx + 1}]: company_id inconsistente.")
                    errores.append(build_error_group(
                        ErrorMessage.COMPANY_DIFFERENT.value, 
                        'invoice.formatted_folio',
                        [invoice['formatted_folio']]
                    ))

                if invoice.get("rfc").replace("-", "") not in rfcs_validos:
                    logger.debug(f"Factura: {invoice.get('formatted_folio')}, [Parcialidad {idx + 1}]: RFC '{invoice.get('rfc')}' no está en {rfcs_validos}.")
                    errores.append(build_error_group(
                        ErrorMessage.RFC_INVALID.value,
                        'invoice.formatted_folio',
                        [invoice.get("rfc").replace("-", ""), ','.join(list(rfcs_validos))]
                    ))

                if str(invoice.get("society")) != society:
                    logger.debug(f"Factura: {invoice.get('formatted_folio')}, [Parcialidad {idx + 1}]: '{invoice.get('company_id')}' no coincide con society '{society}'.")
                    errores.append(build_error_group(
                        'COMPANY_SOCIETY_NOT_CORRESPONDING', 
                        'invoice.formatted_folio',
                        [invoice['formatted_folio']]
                    ))

        return errores
    
    except Exception as e:
        logger.error(f"Error en validación  Parcialidades")
        logger.error(f"Error: {e}")
        return str([build_error_group(
            'INTERNAL_ERROR',
            'payment.reference',
            [partial_data[0]['payment']['reference']]
        )])

def validate_exchange_rate(session_manager, filters):
    try:
        logger.debug(f"Inicia validación en tipo de cambio: {filters}")
        if filters.get("currency_payment_name"):
            currency_payment_name = filters.get("currency_payment_name")
        else:
            currency_payment =  BaseRepository(CatMonedaSat, session_manager.session).get_by_id(filters.get("currency_payment_id"), "cat_moneda_sat_id")
            if not currency_payment:
                logger.error(f"Error: {ErrorMessage.CURRENCY_NOT_EXIST.value}: ID:{filters.get('currency_payment_id')}")
                return {
                    'error': True,
                    'data': ErrorMessage.CURRENCY_NOT_EXIST.value
                }
            
            currency_payment_name = currency_payment.c_moneda

        name =  f"{filters.get('currency_invoice_name')} - {currency_payment_name}"
        conversion_type = BaseRepository(cat_conversion_type, session_manager.session).find_by_name(name)
        if not conversion_type:
            logger.error(f"No se encontró el tipo de conversión: {name}")
            return {
                'error': True,
                'data': ErrorMessage.CURRENCY_NOT_EXIST.value
            }

        return {'error': False, 'data': conversion_type}

    except Exception as e:
        logger.error(f"# Error validación tipo de cambio: {e}")
        return {
            'error': True,
            'data': str(e)
        }


def build_error_group(error_key: str, field: str, values: list[str]):
    return {
        "error_key": error_key,
        "field": field,
        "values": values
    }
