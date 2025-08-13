import json
import logging
import traceback
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pendulum
from result import Err, Ok
from uuid_extensions import uuid7
from application.actions.payments.payments_action import fill_domain_bank_deposit
from domain.entities.payments.payments import Payment
from domain.utils.constants import TZ
from domain.utils.status_enums import Pagos, PagosCopan
from infrastructure.session_manager import SessionManager
from domain.utils.response_message import ErrorMessage, OkMessage

from application.actions.custom_action import register_action
from domain.utils.replace_to_str import replace_to_str
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.payments.bank_deposit import BankDeposit
from domain.entities.filter import FilterBilling
from domain.repositories.catalogs.cat_concept_payment_repository import ConceptPaymentRepository
from domain.repositories.catalogs.cat_formapago_sat_repository import CatFormaPagoRepository
from domain.repositories.customer.customers import CustomerRepository
from domain.repositories.payments.payments import (
    BankDepositRepository, CatTaxesRepository,
    IdentifiedPaymentsRepository, PaymentRepository)
from domain.repositories.catalogs.cat_tax_repository import \
    CatTaxesRepository as CatalogCatTaxesRepository
from application.actions.notifications.notificactions import (
    get_notification_portal_payments_invoices,
    send_notification)

from application.events_manager import DOMAIN_EVENTS

logger = logging.getLogger(__name__)

@register_action("billing-collect.identified-payments.create.in")
def create_identified_payments(data, context):
    try:
        logger.info("Inicio del proceso para crear pagos identificados.")

        with SessionManager() as session_manager:
            session = session_manager.session
            with session.begin():
                identified_payments = IdentifiedPaymentsRepository(session)
                payments_repo = PaymentRepository(session)
                customers_repo = CustomerRepository(session_manager)
                banc_deposits_repo = BankDepositRepository(session_manager)
                formapago_repo = CatFormaPagoRepository(session_manager)
                concept_repo = ConceptPaymentRepository(session_manager)
                tax_repo = CatalogCatTaxesRepository(CatTaxes, session_manager)

                identified_payments_list = data.get("identified_payments") or data.get(
                    "idenfied_payments", []
                )
                logger.debug(
                    f"Lista de pagos identificados recibida: {identified_payments_list}"
                )

                if not isinstance(identified_payments_list, list):
                    return Err(ErrorMessage.FORMAT_IDENTIFIED_PAYMENT.value)

                created_by = context.get("email")

                for payment in identified_payments_list:
                    customer_short_name = payment.get("customer_short_name", "").strip()
                    customer_id = customers_repo.exist_customer_by_short_name(
                        customer_short_name
                    )

                    if not customer_id:
                        return Err(
                            f"Cliente con short_name '{customer_short_name}' no se encuentra en la base de datos."
                        )

                    if not payment.get("cat_formapago_sat"):
                        return Err("El campo 'cat_formapago_sat' es obligatorio.")
                    if not payment.get("cat_concept_payment"):
                        return Err("El campo 'cat_concept_payment' es obligatorio.")

                    cat_formapago_id = formapago_repo.get_id_by_short_name(
                        payment.get("cat_formapago_sat")
                    )
                    if not cat_formapago_id:
                        return Err(
                            f"Forma de pago '{payment.get('cat_formapago_sat')}' no encontrada."
                        )

                    cat_concept_payment_id = concept_repo.get_id_by_short_name(
                        payment.get("cat_concept_payment")
                    )
                    if not cat_concept_payment_id:
                        return Err(
                            f"Concepto de pago '{payment.get('cat_concept_payment')}' no encontrado."
                        )

                    tax_percentage = float(payment.get("tax_percentage", "0").strip())
                    payment_amount = float(
                        str(payment.get("payment_amount", "0")).replace(",", "").strip()
                    )
                    tax_amount = round(payment_amount * (tax_percentage / 100), 2)
                    subtotal_amount = round(payment_amount - tax_amount, 2)
                    cat_tax_id = tax_repo.get_cat_tax_id_by_tax_percentage(
                        tax_percentage
                    )

                    payment.update(
                        {
                            "cat_formapago_sat_id": cat_formapago_id,
                            "cat_concept_payment_id": cat_concept_payment_id,
                            "updated_by": created_by,
                            "created_by": created_by,
                            "customer_id": str(customer_id),
                            "tax_amount": tax_amount,
                            "subtotal_amount": subtotal_amount,
                            "cat_tax_id": str(cat_tax_id) if cat_tax_id else None,
                        }
                    )

                matched_payments = (
                    identified_payments.exist_identified_payment_in_payment_sap(
                        identified_payments_list
                    )
                )
                matched_dict = {
                    (p.get("reference") or "").strip().upper(): p.get("payment_id")
                    for p in matched_payments
                }
                matched_refs = set(matched_dict.keys())

                already_related_ids = identified_payments.get_related_payment_ids()
                used_payment_ids = set()

                for payment in identified_payments_list:
                    reference = (payment.get("reference") or "").strip().upper()
                    payment_id = matched_dict.get(reference)
                    if payment_id and payment_id not in used_payment_ids:
                        payment["payment_id"] = payment_id
                        used_payment_ids.add(payment_id)

                not_related = [
                    p
                    for p in identified_payments_list
                    if not p.get("payment_id")
                    or p.get("payment_id") not in already_related_ids
                ]

                logger.debug(f"Pagos a insertar: {not_related}")

                unmatched = [
                    p
                    for p in identified_payments_list
                    if (p.get("reference") or "").strip().lower() not in matched_refs
                ]

                if not_related:
                    logger.info(
                        f"Se insertarán {len(not_related)} pagos identificados nuevos o desasociados."
                    )
                    identified_payments.add_identified_payment(
                        {"identified_payments": not_related}
                    )

                    for p in not_related:
                        payment_id = p.get("payment_id")
                        if payment_id:
                            identified_payments.update_customer_id_for_payment(
                                payment_id=payment_id,
                                customer_id=p["customer_id"],
                                tax_amount=p.get("tax_amount"),
                                subtotal_amount=p.get("subtotal_amount"),
                                cat_tax_id=p.get("cat_tax_id"),
                                cat_formapago_sat_id=p.get("cat_formapago_sat_id"),
                                cat_concept_payment_id=p.get("cat_concept_payment_id"),
                                updated_by=created_by,
                                balance=p.get("payment_amount", 0),
                            )
                        else:
                            logger.warning(
                                f"Pago sin payment_id, se omite la actualización: reference='{p.get('reference')}'"
                            )

                    for payment_data in not_related:
                        payment_id = payment_data.get("payment_id")
                        if not payment_id:
                            logger.warning(
                                f"No se puede procesar partial_payment_create_in sin payment_id: reference='{payment_data.get('reference')}'"
                            )
                            continue

                        payment = payments_repo.get_payment_id(
                            payment_data["payment_id"]
                        )
                        customer_id = (
                            payment_data.get("customer_id") or payment.customer_id
                        )
                        bank_deposit_obj = banc_deposits_repo.get_payment_id(
                            payment.bank_deposit_id
                        )

                        payment_dict = {
                            "payment_id": str(payment.payment_id),
                            "total_amount": str(payment.total_amount),
                            "subtotal_amount": str(payment.subtotal_amount),
                            "tax_amount": str(payment.tax_amount),
                            "financial_expense": str(payment.financial_expense),
                            "cat_moneda_sat_id": str(payment.cat_moneda_sat_id),
                            "bank_account": str(payment.bank_account),
                            "bank_link": str(payment.bank_link),
                            "cat_banking_institution_id": str(
                                payment.cat_banking_institution_id
                            ),
                            "reference_bankfeed": str(payment.reference_bankfeed),
                            "serial_number": str(payment.serial_number),
                            "payment_date": str(payment.payment_date),
                            "description": str(payment.description),
                            "bank_deposit_id": str(payment.bank_deposit_id),
                            "cat_tax_id": str(payment.cat_tax_id),
                            "customer_id": str(customer_id),
                            "cat_formapago_sat_id": str(payment.cat_formapago_sat_id),
                            "cat_concept_payment_id": str(
                                payment.cat_concept_payment_id
                            ),
                        }

                        partial_payment_data = {
                            "payment": [payment_dict],
                            "bank_deposit": (
                                filter_bank_deposit_fields(
                                    bank_deposit_obj.model_dump(mode="json")
                                )
                                if bank_deposit_obj
                                else None
                            ),
                        }

                        logger.info(
                            f"Ejecutando partial_payment_create_in con: {partial_payment_data}"
                        )
                        DOMAIN_EVENTS[context["event"]][0][
                            "data"
                        ] = partial_payment_data

                response = {
                    "status": OkMessage.SUCCESSFUL_OPERATION.name,
                    "inserted_count": len(not_related),
                    "inserted_references": [p.get("reference") for p in not_related],
                    "inserted_payment_ids": [
                        p.get("payment_id") for p in not_related if p.get("payment_id")
                    ],
                    "unmatched_count": len(unmatched),
                    "unmatched_references": [p.get("reference") for p in unmatched],
                    "unmatched_payment_ids": [
                        p.get("payment_id") for p in unmatched if p.get("payment_id")
                    ],
                }

                logger.info(f"Proceso completado. Resumen: {response}")
                return Ok(response)

    except Exception as e:
        logger.critical(f"Error crítico en create_identified_payments: {e}")
        return Err(f"{e}")

@register_action("billing-collect.identified-payments.list.in")
def generate_payment_invoice_proposal(data, context):
    try:
        logger.info("Inicio de ejecución de generate_payment_invoice_proposal")

        session = SessionManager().session
        with session.begin():
            filters = FilterBilling(**data)
            logger.debug(f"Filtros construidos: {filters}")

            identified_payments = IdentifiedPaymentsRepository(session)
            results = identified_payments.get_proposal_by_customer_invoice_payment(
                filters
            )

            if not results:
                logger.warning("No se encontraron propuestas de pago.")
                return Ok(
                    {
                        "total_results": 0,
                        "page": filters.page,
                        "max_rows": filters.max_rows,
                        "data": [],
                    }
                )

            proposal_data = []
            for row in results:
                proposal_data.append(
                    {
                        "payment_id": str(row.payment_id),
                        "payment_date": row.payment_date.strftime("%Y-%m-%d"),
                        "reference_bankfeed": row.reference_bankfeed,
                        "financial_expense": float(row.financial_expense or 0),
                        "customer_id": str(row.customer_id),
                        "customer_short_name": row.customer_short_name,
                        "customer_name": row.customer_name,
                        "company_id": str(row.company_id),
                        "payment_amount": round(float(row.payment_amount or 0), 2),
                        "payment_balance": float(row.payment_balance or 0),
                        "payment_tax_id": str(row.payment_tax_id),
                        "cat_formapago_sat_id": str(row.cat_formapago_sat_id),
                        "forma_pago": row.forma_pago,
                        "cat_concept_payment_id": str(row.cat_concept_payment_id),
                        "concept_payment": row.concept_payment,
                        "moneda": row.moneda,
                        "moneda_short_name": row.moneda_short_name,
                        "banking_institution": row.banking_institution,
                        "invoice_id": str(row.invoice_id),
                        "folio": row.folio,
                        "date_invoice": row.date_invoice.strftime("%Y-%m-%d"),
                        "invoice_amount": round(float(row.invoice_amount or 0), 2),
                        "invoice_subtotal": float(row.invoice_subtotal or 0),
                        "invoice_tax_id": str(row.invoice_tax_id),
                        "invoice_balance": round(float(row.invoice_balance or 0), 2),
                        "payment_status_name": row.payment_status_name,
                        "invoice_status_name": row.invoice_status_name,
                    }
                )

            start_index = filters.page * filters.max_rows
            end_index = start_index + filters.max_rows
            paginated_data = proposal_data[start_index:end_index]

            logger.info(
                f"Se retornan {len(paginated_data)} resultados paginados de un total de {len(proposal_data)}."
            )
            return Ok(
                {
                    "total_results": len(proposal_data),
                    "page": filters.page,
                    "max_rows": filters.max_rows,
                    "data": paginated_data,
                }
            )

    except Exception as e:
        logger.critical(f"Error crítico en generate_payment_invoice_proposal: {e}")
        return Err(f"{e}")

@register_action("billing-collect.notification-identified-payments.create.in")
def generate_notification_portal_payment(data, context):
    try:
        logger.info("Inicio de ejecución de generate_notification_portal_payment")

        session = SessionManager().session
        with session.begin():
            payment_repo = IdentifiedPaymentsRepository(session)

            payments_ids = data.get("payments_ids", [])
            invoices_folios = data.get("invoices_formatted_folio", [])

            logger.debug(f"IDs de pagos recibidos: {payments_ids}")
            logger.debug(f"Folios de facturas recibidos: {invoices_folios}")

            if not payments_ids or not invoices_folios:
                logger.warning(
                    "Faltan datos requeridos: payments_ids o invoices_formatted_folio"
                )
                return Err("Faltan datos: payments_ids o invoices_formatted_folio")

            payment_invoice_data = payment_repo.get_complete_payment_invoice_mapping(
                payments_ids, invoices_folios
            )
            logger.info("Se obtuvo correctamente el mapeo de pagos y facturas.")
            logger.debug(f"Payment-Invoice Data Mapping: {payment_invoice_data}")

            notifications = get_notification_portal_payments_invoices(session)
            logger.info("Se obtuvieron las notificaciones configuradas.")
            logger.debug(f"Notifications: {notifications}")

            if not notifications:
                logger.warning("No se encontraron notificaciones configuradas.")
                return Err("No hay notificaciones configuradas.")

            notificacion_enviada = False

            for item_notification in notifications:
                if (
                    item_notification.get("name")
                    == "application_portal_payments_invoices"
                ):
                    logger.info(
                        "Se encontró la notificación esperada: application_portal_payments_invoices"
                    )
                    generate_payment_invoice_notification(
                        payment_invoice_data,
                        item_notification,
                        session,
                        context["event"],
                    )
                    notificacion_enviada = True

            if not notificacion_enviada:
                logger.warning(
                    "No se encontró una notificación con name = 'application_portal_payments_invoices'"
                )
                return Err(
                    "No se encontró una notificación con name = 'application_portal_payments_invoices'."
                )

            logger.info("Notificación generada correctamente.")
            return Ok("Notificación generada correctamente.")

    except Exception as e:
        logger.critical(f"Error crítico en generate_notification_portal_payment: {e}")
        return Err(f"{e}")

def generate_payment_invoice_notification(
    payment_invoice_data, structure, session, event
):
    try:
        logger.info("Iniciando generación de notificación para portal de pagos")

        new_structure = structure.copy()

        logger.debug("Generando HTML para la tabla de pagos-facturas...")
        html_table = generate_payment_invoice_table_html(payment_invoice_data)
        logger.debug("HTML generado correctamente.")

        del new_structure["name"]
        new_structure["notification_id"] = str(uuid7())
        logger.debug(
            f"UUID de notificación generado: {new_structure['notification_id']}"
        )

        data_map = {
            "customer_name": payment_invoice_data["data"].get("customer_name", "---"),
            "short_name": payment_invoice_data["data"].get(
                "customer_short_name", "---"
            ),
            "total_amount": f"{sum(p.get('total_amount', 0) for p in payment_invoice_data['data'].get('payments', [])):,.2f}",
            "payment_invoice": html_table,
        }

        logger.debug("Comenzando reemplazo de claves en la estructura de contenido.")
        for i, item in enumerate(new_structure.get("content", [])):
            try:
                key = item.get("key")
                item["value"] = data_map.get(key, "---")
                item.pop("key", None)
            except Exception as e:
                logger.error(f"[{i}] Error procesando item de content: {e}")
                logger.error(traceback.format_exc())

        new_structure = {"notification_data": replace_to_str(new_structure)}
        logger.debug("Estructura final de notificación preparada correctamente.")

        result = send_notification(new_structure, event)
        logger.info(f"Resultado del envío de notificación: {result}")

    except Exception as e:
        logger.critical(f"Error crítico en generate_payment_invoice_notification: {e}")
        logger.error(traceback.format_exc())

def build_html_row(payment, invoice, promissory_by_folio, customer_short_name):
    reference = payment.get("reference_bankfeed", "---")
    company_name = payment.get("company_name", "---")
    moneda_payment = payment.get("moneda_payment", "---")
    monto = payment.get("total_amount", 0)
    fecha_pago = payment.get("payment_date", "---")
    tipo_cambio = payment.get("exchange_rate", 1)

    folio = invoice.get("folio", "---")
    contrato = invoice.get("contract_short_name", "---")
    moneda_factura = invoice.get("moneda_invoice", "---")
    monto_factura = invoice.get("total_amount", 0)
    fecha_factura = invoice.get("invoice_date", "---")
    payment_aplication_date = invoice.get("payment_aplication_date", "---")

    monto_relacionado = invoice.get("amount_total", 0)
    fecha_aplicacion = invoice.get("relation_date", "---")

    pagarés = promissory_by_folio.get(folio, [])

    if not pagarés:
        logger.debug(f"Generando fila para factura sin pagarés: {folio}")
        return f"""
        <tr>
            <td>{customer_short_name}</td>
            <td>{company_name}</td>
            <td>{reference}</td>
            <td>{moneda_payment}</td>
            <td>{monto:,.2f}</td>
            <td>{fecha_pago}</td>
            <td>{folio}</td>
            <td>{contrato}</td>
            <td>{moneda_factura}</td>
            <td>{tipo_cambio}</td>
            <td>{monto_factura:,.2f}</td>
            <td>{fecha_factura}</td>
            <td>{monto_relacionado:,.2f}</td>
            <td>{payment_aplication_date}</td>
            <td>{fecha_aplicacion}</td>
            <td>---</td>
            <td>---</td>
            <td>---</td>
        </tr>
        """
    else:
        html_rows = ""
        logger.debug(f"Generando filas para factura con pagarés: {folio}")
        for pagare in pagarés:
            tipo_pagare = pagare.get("promissory_note_type", "---")
            monto_pagare = pagare.get("related_amount", 0)
            documento = "DOC-001"
            html_rows += f"""
            <tr>
                <td>{customer_short_name}</td>
                <td>{company_name}</td>
                <td>{reference}</td>
                <td>{moneda_payment}</td>
                <td>{monto:,.2f}</td>
                <td>{fecha_pago}</td>
                <td>{folio}</td>
                <td>{contrato}</td>
                <td>{moneda_factura}</td>
                <td>{tipo_cambio}</td>
                <td>{monto_factura:,.2f}</td>
                <td>{fecha_factura}</td>
                <td>{monto_relacionado:,.2f}</td>
                <td>{payment_aplication_date}</td>
                <td>{fecha_aplicacion}</td>
                <td>{tipo_pagare}</td>
                <td>{documento}</td>
                <td>{monto_pagare:,.2f}</td>
            </tr>
            """
        return html_rows

def generate_payment_invoice_table_html(payment_invoice_data):
    logger.info("Generando tabla HTML para notificación de pagos identificados.")

    data = payment_invoice_data.get("data", {})
    customer_short_name = data.get("customer_short_name", "---")
    customer_name = data.get("customer_name", "---")

    html = """
    <table border="1" style="border-collapse: collapse; width: 100%; font-size: 12px;">
        <thead>
            <tr>
                <th>Cliente</th>
                <th>Razón Social</th>
                <th>Referencia SAP</th>
                <th>Moneda</th>
                <th>Monto</th>
                <th>Fecha de pago</th>
                <th>Folio Factura</th>
                <th>Contrato</th>
                <th>Moneda Factura</th>
                <th>Tipo de Cambio</th>
                <th>Monto Factura</th>
                <th>Fecha de factura</th>
                <th>Monto aplicado</th>
                <th>Fecha de aplicación</th>
                <th>Fecha de aplicación contable</th>
                <th>Tipo Pagare</th>
                <th>Documento</th>
                <th>Monto aplicado a pagaré</th>
            </tr>
        </thead>
        <tbody>
    """

    payments = data.get("payments", [])
    invoices = data.get("invoices", [])
    promissory_notes = data.get("promissory_notes", [])

    logger.debug(f"Cantidad de pagos: {len(payments)}")
    logger.debug(f"Cantidad de facturas: {len(invoices)}")
    logger.debug(f"Cantidad de pagarés: {len(promissory_notes)}")

    promissory_by_folio = {}
    for promissory in promissory_notes:
        folio = promissory.get("formatted_folio")
        if folio not in promissory_by_folio:
            promissory_by_folio[folio] = []
        promissory_by_folio[folio].append(promissory)

    if len(payments) == 1 and len(invoices) > 1:
        logger.debug("Caso: Un solo pago, múltiples facturas")
        payment = payments[0]
        for invoice in invoices:
            html += build_html_row(
                payment, invoice, promissory_by_folio, customer_short_name
            )
    else:
        logger.debug("Caso: múltiples pagos y facturas (emparejamiento por zip)")
        for payment, invoice in zip(payments, invoices):
            html += build_html_row(
                payment, invoice, promissory_by_folio, customer_short_name
            )

    html += """
        </tbody>
    </table>
    """

    logger.info("Tabla HTML generada correctamente.")
    return html

@register_action("billing-collect.identified-payments.update.in")
def update_cat_formapago_and_concept_payment_in_payments(data, context):
    try:
        logger.info(
            "Inicio de ejecución de update_cat_formapago_and_concept_payment_in_payments"
        )

        with SessionManager() as session_manager:
            session = session_manager.session
            with session.begin():
                identified_payments_repo = IdentifiedPaymentsRepository(session)
                banc_deposits_repo = BankDepositRepository(session_manager)

                identified_payments_list = data.get("identified_payments", [])
                logger.debug(
                    f"Lista de datos recibida para actualizar: {identified_payments_list}"
                )

                if not isinstance(identified_payments_list, list):
                    logger.warning("El formato de identified_payments no es una lista.")
                    return Err(ErrorMessage.FORMAT_IDENTIFIED_PAYMENT.value)

                updated_payments = (
                    identified_payments_repo.update_formapago_concept_payment(
                        identified_payments_list, updated_by=context.get("email")
                    )
                )

                for payment in updated_payments:
                    customer_id = payment.customer_id
                    bank_deposit_obj = banc_deposits_repo.get_payment_id(
                        payment.bank_deposit_id
                    )

                    payment_dict = {
                        "payment_id": str(payment.payment_id),
                        "total_amount": str(payment.total_amount),
                        "subtotal_amount": str(payment.subtotal_amount),
                        "tax_amount": str(payment.tax_amount),
                        "financial_expense": str(payment.financial_expense),
                        "cat_moneda_sat_id": str(payment.cat_moneda_sat_id),
                        "bank_account": str(payment.bank_account),
                        "bank_link": str(payment.bank_link),
                        "cat_banking_institution_id": str(
                            payment.cat_banking_institution_id
                        ),
                        "reference_bankfeed": str(payment.reference_bankfeed),
                        "serial_number": str(payment.serial_number),
                        "payment_date": str(payment.payment_date),
                        "description": str(payment.description),
                        "cat_tax_id": str(payment.cat_tax_id),
                        "customer_id": str(customer_id),
                        "cat_formapago_sat_id": str(payment.cat_formapago_sat_id),
                        "cat_concept_payment_id": str(payment.cat_concept_payment_id),
                    }

                    partial_payment_data = {
                        "payment": [payment_dict],
                        "bank_deposit": (
                            filter_bank_deposit_fields(
                                bank_deposit_obj.model_dump(mode="json")
                            )
                            if bank_deposit_obj
                            else None
                        ),
                    }

                    logger.info(
                        f"Ejecutando partial_payment_create_in con: {partial_payment_data}"
                    )
                    DOMAIN_EVENTS[context["event"]][0]["data"] = partial_payment_data

        logger.info("Actualización completada exitosamente.")
        return Ok(OkMessage.SUCCESSFUL_OPERATION.name)

    except Exception as e:
        logger.critical(
            f"Error crítico en update_cat_formapago_and_concept_payment_in_payments: {e}"
        )
        return Err(str(e))

def filter_bank_deposit_fields(bank_deposit_dict):
    valid_fields = {
        "bank_deposit_id",
        "bankfeed_payment_id",
        "cat_banking_institution_id",
        "customer_id",
        "subsidiary_id",
        "company_id",
        "concept",
        "bank_account",
        "bank_link",
        "bank_deposit_date",
        "serial_number",
        "cat_formapago_sat_id",
        "total_amount",
        "cat_moneda_sat_id",
        "reference_bankfeed",
        "exchange_type",
        "customers_reference_key",
        "object_status_id",
        "created_by",
        "created_at",
        "updated_by",
        "updated_at",
        "payment_id",
        "operation_number",
        "banco_emisor",
        "rfc_emisor",
        "banco_ordenante",
        "rfc_ordenante",
        "banco_receptor",
        "rfc_receptor",
        "customer_integration_id",
    }
    return {
        k: str(v) if v is not None else ""
        for k, v in bank_deposit_dict.items()
        if k in valid_fields
    }

def build_payment_data(context, bank_deposit):
    payments = []
    bank_deposit_out = []
    logger.info("Building payment and bank deposit to save")

    try:
        with SessionManager() as session_manager:
            for data in bank_deposit:
                payment_id = str(uuid7())

                bank_deposit_date = str(data.get("bank_deposit_date", None))
                payment_date = None
                if bank_deposit_date:
                    utc_time = datetime.fromisoformat(bank_deposit_date)
                    local_time = utc_time.astimezone(ZoneInfo("America/Mexico_City"))
                    payment_date = local_time.strftime("%Y-%m-%dT%H:%M:%S.%f%z")

                total = Decimal(data.get("total_amount"))
                subtotal_amount = total
                tax_amount = 0
                if data.get("cat_tax_id"):
                    tax_repository = CatTaxesRepository(session_manager)
                    tax = tax_repository.get_cat_taxes(data.get("cat_tax_id"))
                    _subtotal_amount = total / (1 + Decimal(tax.tax_number))
                    subtotal_amount = round(_subtotal_amount, 2)
                    _tax_amount = total - subtotal_amount
                    tax_amount = round(_tax_amount, 2)

                data["payment_id"] = payment_id
                data["total_amount"] = round(total, 2)
                data["subtotal_amount"] = subtotal_amount
                data["tax_amount"] = tax_amount
                data["balance"] = round(total, 2)
                data["payment_date"] = payment_date
                data["exchange_type"] = "1"
                data["description"] = data.get("concept", "")
                data["created_by"] = context.get("email", "")
                data["created_at"] = pendulum.now(TZ)
                data["updated_by"] = context.get("email", "")
                data["updated_at"] = pendulum.now(TZ)

                filtered_data = {k: v for k, v in data.items() if k in BankDeposit.__table__.columns.keys()}
                data_bank_deposit = BankDeposit(**filtered_data)

                data_bank_deposit.bank_deposit_date = data.get("payment_date")
                data_bank_deposit.bank_deposit_date = datetime.strptime(
                    (payment_date), "%Y-%m-%dT%H:%M:%S.%f%z"
                )
                data_bank_deposit.object_status_id = (
                    Pagos.ASOCIADO_COPAN.value
                    if data.get("customer_id") is not None
                    else PagosCopan.CREADO.value
                )

                payment_fields = Payment.__fields__.keys()
                filtered_data = {k: v for k, v in data.items() if k in payment_fields}
                data_payment = Payment(**filtered_data)
                data_payment.object_status_id = Pagos.CREADO_COPAN.value
                data_payment.object_status_id = (
                    Pagos.SIN_APLICAR_COPAN.value
                    if data.get("customer_id") is not None
                    else PagosCopan.CREADO.value
                )

                bank_deposit_repository = BankDepositRepository(session_manager)

                exist_bank_deposit = bank_deposit_repository.validate_bank_deposit_exist(
                    data_bank_deposit
                )

                if exist_bank_deposit != []:
                    return Err(
                        f"Payment_with_reference_{exist_bank_deposit[0].reference_bankfeed}_and_station_{exist_bank_deposit[0].name}_already_exists_in_year_{str(exist_bank_deposit[0].year)}"
                    )

                bank_deposit_repository.deposit_add(data_bank_deposit)

                payment_repository = PaymentRepository(session_manager.session)
                payment_repository.payment_add(data_payment)

                try:
                    logger.info(f"payment_id Guardado: {data_payment.payment_id}")
                    payment_result = payment_repository.get_payment_id(data_payment.payment_id)
                    payment_result = fill_domain_payment(payment_result)
                    bank_deposit_result = bank_deposit_repository.get_payment_id(
                        data_bank_deposit.bank_deposit_id
                    )
                    bank_deposit_result = fill_domain_bank_deposit(bank_deposit_result)

                    payments.append(payment_result)
                    bank_deposit_out = bank_deposit_result

                    logger.info(f" new payment: {json.dumps(payment_result, indent=4, default=str)}")
                except Exception as e:
                    logger.error(f"payment_create_in: {e}")
                    return Err(ErrorMessage.PAYMENT_NO_FOUND.value)

    except Exception as e:
        msjError = "Error al crear el pago: " + " Error: " + str(e)
        logger.error(msjError)
        return Err(msjError)
           
    result_data = {
        "payment": payments,
        "bank_deposit": bank_deposit_out,
    }

    logger.info("Data OUT:%s", json.dumps(result_data, indent=4, ensure_ascii=False))

    return Ok(result_data)

def fill_domain_payment(data):
    try:
        logger.debug(f"fill_domain_payment: {data}")

        result_data = {
            "payment_id": data.payment_id,
            "customer_id": data.customer_id,
            "subsidiary_id": data.subsidiary_id,
            "company_id": data.company_id,
            "payment_date": data.payment_date,
            "total_amount": data.total_amount,
            "subtotal_amount": data.subtotal_amount,
            "cat_tax_id": data.cat_tax_id,
            "tax_amount": data.tax_amount,
            "financial_expense": data.financial_expense,
            "serial_number": data.serial_number,
            "description": data.description,
            "bank_account": data.bank_account,
            "bank_link": data.bank_link,
            "cat_formapago_sat_id": data.cat_formapago_sat_id,
            "cat_banking_institution_id": data.cat_banking_institution_id,
            "cat_moneda_sat_id": data.cat_moneda_sat_id,
            "customers_reference_key": data.customers_reference_key,
            "reference_bankfeed": data.reference_bankfeed,
            "object_status_id": data.object_status_id,
            "retention": data.retention,
            "financial_expense_apply": data.financial_expense_apply,
            "bank_deposit_id": data.bank_deposit_id,
            "cat_concept_payment_id": data.cat_concept_payment_id,
            "customer_integration_id": data.customer_integration_id,
        }

        return replace_to_str(result_data)

    except Exception as e:
        logger.error(f"fill_domain_payment: {e}")
        raise e