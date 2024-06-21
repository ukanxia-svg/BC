import json
import logging
from sqlalchemy.exc import IntegrityError
import pendulum
from datetime import datetime, timedelta
from decimal import Decimal
from uuid_extensions import uuid7
from domain.entities.addendas.addendas import (
    RegistersAddendasDetails,
    RegistersAddendasHeaders,
)
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.credit.credit import CfdisRelationship
from domain.entities.invoice.flat_fee import FlatFees
from domain.repositories.addendas.addendas import RegisterAddendasRepository
from domain.repositories.catalogs.cat_object import CatObjectRepository
from domain.repositories.invoice.flat_fees_repository import FlatFeesRepository
from domain.repositories.invoice.invoice_repository import InvoiceRepository
from domain.repositories.cfdis.cfdis import CFDIRepository
from domain.utils.constants import ErrorCode
from result import Ok, Err
from domain.utils.constants import TZ
from domain.utils.business_constants import Business_constants
from domain.entities.invoice.invoice_classification import InvoiceClassification
from domain.utils.constants import TZ
from domain.utils.data_sanitization_utils import deep_type_to_string, sanatize_data
from domain.utils.replace_to_str import replace_to_str
from domain.utils.status_enums import Facturas
from domain.utils.validation_data import (
    validation_data,
    validate_cuenta_terceros,
    validate_invoice_classification,
)
from infrastructure.session_manager import SessionManager

from domain.repositories.catalogs.cat_sansa_rates_repository import (
    CatSansaRatesRepository,
)
from domain.entities.invoice.invoices import Invoices
from domain.entities.catalogs.cat_sansa_airplanes import CatSansaAirplanes
from domain.entities.catalogs.cat_sansa_rates import CatSansaRates
from domain.entities.invoice.invoice_details import InvoiceDetails
from domain.entities.invoice.invoice_fix_data import InvoiceFixData
from domain.entities.invoice.general_public import GeneralPublic
from domain.entities.invoice.flight_plan import FlightPlan
from domain.entities.invoice.invoice_cuenta_terceros import InvoiceCuentaTerceros
from domain.entities.invoice.billing_policy_setup import PolicySetup
from application.actions.custom_action import register_action
from domain.entities.filter import (
    FilterBilling,
    FilterInvoiceForCFDIRelationship,
    FilterPolicyByClassification,
    FilterStatusByObject
)
from domain.utils.status_proxy import StatusProxy
from domain.entities.contracts.contracts_invoice import ContractsInvoice

USER_ACTIONS = "MJTH"

logger = logging.getLogger(__name__)

@register_action("billing-collect.invoice.create.in")
def invoice_created(data, context):

    with SessionManager() as session_manager:
        repository = InvoiceRepository(Invoices, session_manager)
        register_addendas_repository = RegisterAddendasRepository(session_manager)
        email = context["email"]

        for global_invoice in data.get("invoice"):
            data_invoice = Invoices(**global_invoice)
            data_invoice_fixed = InvoiceFixData(
                **global_invoice.get("invoice_fixed_data")
            )
            exchange_rate = global_invoice.get("exchange_rate")
            general_public_info = global_invoice.get("general_public")
            data_invoice_details = global_invoice.get("invoice_details")
            data_invoice_classification = InvoiceClassification(
                **global_invoice.get("invoice_classification")
            )
            data_general_public = None
            amount_retained = 0
            type_retained = None

            import_retained = global_invoice.get("import_retained")
            retained_discount = Decimal(0.0)

            if global_invoice.get("registers_addendas_headers"):
                for register_header in global_invoice.get("registers_addendas_headers"):
                    register_addendas_repository.add_header_register(
                        RegistersAddendasHeaders(**register_header)
                    )

            if global_invoice.get("flat_fees"):
                flat_fees_repository = FlatFeesRepository(FlatFees, session_manager)
                flat_fees_repository.insert(global_invoice.get("flat_fees"))

            try:
                data_invoice.customer_id = data_invoice_fixed.customer_id
                data_invoice.date_invoice = pendulum.now(tz=TZ)
                data_invoice.date_create = pendulum.now(tz=TZ)
                data_invoice.date_upgrade = pendulum.now(tz=TZ)
                data_invoice.is_electronic = True
                data_invoice.created_by = email
                data_invoice.updated_by = email
                data_invoice.object_status_id= Facturas.EN_TRANSITO.value

                discount = Decimal(0.0)
                subtotal = Decimal(0.0)
                if import_retained:
                    amount_retained = float(import_retained.get("amount_retained", 0))
                    type_retained = import_retained.get("type_retained", "fixed")
                    retained_discount = import_retained_calculations(
                        amount_retained, type_retained, subtotal
                    )
                    subtotal -= Decimal(retained_discount)
                total = Decimal(0.0)
                iva = Decimal(0.0)
                tasa_iva = global_invoice.get("tax_number")
                tasa_iva = float(tasa_iva)
                invoice_calculated_iva_witheld = Decimal(0.0)
                invoice_calculated_iva_ieps = Decimal(0.0)

                if data_invoice_details:
                    if invoices_details_insert(
                        data_invoice_details,
                        email,
                        data_invoice.invoice_id,
                        tasa_iva,
                        exchange_rate,
                        repository,
                    ):
                        for details in data_invoice_details:
                            detail_quantity = details.get("quantity")
                            detail_unit_price = details.get("unit_price")
                            detail_discount = details.get("discount")
                            detail_tasa_iva_witheld = details.get("iva_amount_withheld")
                            detail_tasa_iva_ieps = details.get("ieps_amount")

                            detail_subtotal = Decimal(detail_quantity) * Decimal(
                                detail_unit_price
                            )
                            detial_calculated_iva_witheld = Decimal(
                                detail_tasa_iva_witheld
                            ) * Decimal(detail_subtotal)
                            detail_calculated_iva_ieps = Decimal(
                                detail_tasa_iva_ieps
                            ) * Decimal(detail_subtotal)

                            invoice_calculated_iva_witheld += (
                                detial_calculated_iva_witheld
                            )
                            invoice_calculated_iva_ieps += detail_calculated_iva_ieps
                            subtotal += Decimal(detail_subtotal)
                            discount += Decimal(detail_discount)

                            if details.get("registers_addendas_details"):
                                for register_detail in details.get(
                                    "registers_addendas_details"
                                ):
                                    register_addendas_repository.add_details_register(
                                        RegistersAddendasDetails(**register_detail)
                                    )

                iva = float(subtotal) * tasa_iva
                total = (
                    ((float(iva) + float(subtotal)) - float(discount))
                    - float(invoice_calculated_iva_witheld)
                ) + float(invoice_calculated_iva_ieps)
                data_invoice.subtotal = str(float(subtotal))
                data_invoice.total = str(float(total))
                data_invoice.iva_amount = str(float(iva))
                data_invoice.discount = discount
                data_invoice.iva_amount_withheld = invoice_calculated_iva_witheld
                data_invoice.ieps_amount = invoice_calculated_iva_ieps
                data_invoice.amount_retained = str(float(amount_retained))
                data_invoice.type_retained = type_retained
                repository.insert(data_invoice)

                cfdi_repository = CFDIRepository(session_manager)
                proxy = StatusProxy()            
   
                for relationship in global_invoice["related_cfdis"]:
                    relationship["object_status_id"] = proxy.buscar_por_nombre(
                        "SUSTITUCION", relationship["object_status_id"]
                    )
                    cfdi_repository.cfdi_add_relationship(CfdisRelationship(**relationship))

                data_invoice_fixed.created_by = email
                data_invoice_fixed.updated_by = email
                data_invoice_fixed.invoice_id = data_invoice.invoice_id
                repository.insert(data_invoice_fixed)

                if (
                    data_invoice_fixed.rfc == Business_constants.RFC_GENERAL_PUBLIC
                    and general_public_info
                ):
                    attribute_list = ["year"]
                    if validation_data(attribute_list, general_public_info) == False:
                        return Err(f"Missing attribute: {str(attribute_list)}")
                    data_general_public = GeneralPublic(**general_public_info)
                if data_general_public:
                    data_general_public.document_id = data_invoice.invoice_id
                    data_general_public.created_by = email
                    data_general_public.updated_by = email
                    repository.insert(data_general_public)

                if data_invoice_classification:
                    invoice_classification_insert(
                        data_invoice_classification, data_invoice.invoice_id, repository
                    )

                return Ok("invoice created successful")
            except Exception as e:
                return Err(f"Unexpected error: {str(e)}")

def import_retained_calculations(amount_retained, type_retained, subtotal):
    if type_retained == "Millar":
        percentage_value = amount_retained / 100
        return 1000 * percentage_value
    elif type_retained == "Porcentaje":
        return (amount_retained / 100) * subtotal
    return 0

def flight_plane_create(
    data, email, invoice_id, detail: InvoiceDetails, iva, exchange_rate, repository
):
    data_flight_plan = FlightPlan(**data)
    cat_sansa_rate_id = data.get("cat_sansa_rate_id")

    with SessionManager() as session_manager:
        cat_sansa_rates_repository = CatSansaRatesRepository(
            CatSansaRates, session_manager
        )
        data_cat_sansa_rates = cat_sansa_rates_repository.get_cat_sansa_rate_by_id(
            cat_sansa_rate_id
        )

        # SE OBTIENEN LOS VALORES
        fact_flight_date = data_flight_plan.flight_date
        fact_arrival_hour = datetime.strptime(
            fact_flight_date + " " + data_flight_plan.arrival_hour, "%d-%m-%Y %H:%M"
        )
        fact_checkin_hour = datetime.strptime(
            fact_flight_date + " " + data_flight_plan.checkin_hour, "%d-%m-%Y %H:%M"
        )
        hour_rate = int(data_cat_sansa_rates.flight_hour)
        fact_await_time = datetime.strptime(data_flight_plan.await_time, "%H:%M").time()

        fact_await_time_minuts = fact_await_time.hour * 60 + fact_await_time.minute

        fact_hour_delay = int(data_cat_sansa_rates.hour_delay)
        fact_baggage_kg = int(data_flight_plan.baggage_kg)
        fact_weight = int(data_cat_sansa_rates.weight)
        fact_baggage_pieces = int(data_flight_plan.baggage_pieces)
        fact_luggage = int(data_cat_sansa_rates.luggage)
        fact_overnight = int(data_flight_plan.overnight)
        fact_rate_overnight = int(data_cat_sansa_rates.overnight)
        fact_discount = data_cat_sansa_rates.discount
        exchange_rate = float(exchange_rate)

        # HACIENDO LOS CALCULOS
        total_minuts = hour_rate / 60
        if fact_arrival_hour < fact_checkin_hour:
            fact_arrival_hour += timedelta(days=1)

        fact_diferencia = fact_arrival_hour - fact_checkin_hour
        fact_diferencia_minutes = fact_diferencia.total_seconds() / 60

        sum_total_minuts = fact_diferencia_minutes + fact_await_time_minuts
        amount_minuts_flight = fact_diferencia_minutes * total_minuts
        amount_await_minutes = fact_await_time_minuts * fact_hour_delay
        amount_baggage_kg = fact_baggage_kg * fact_weight
        amount_overnight = fact_overnight * fact_rate_overnight
        amount_luggage = fact_baggage_pieces * fact_luggage
        amount_subtotal = (
            amount_minuts_flight
            + amount_await_minutes
            + amount_baggage_kg
            + amount_luggage
            + amount_overnight
        ) - float(fact_discount)
        amount_iva = amount_subtotal * 0.16
        amount_total = (amount_subtotal + amount_iva) * exchange_rate

        try:
            # FLIGHT PLAN
            data_flight_plan.flight_plan_id = uuid7()
            data_flight_plan.invoice_id = invoice_id
            data_flight_plan.invoice_detail_id = detail.invoice_detail_id
            detail.subtotal = amount_subtotal
            detail.total = amount_total
            amount_iva = iva
            data_flight_plan.created_by = email
            data_flight_plan.updated_by = email
            repository.insert(data_flight_plan)

            return Ok("Flight Plan created successful")
        except Exception as e:
            print(f"HOALALAL {e}")
            return Err(ErrorCode.EVENT_NOT_FOUND.value)


def invoices_details_insert(
    data, email, invoice_id, tasa_iva, exchange_rate, repository
):
    try:

        for details in data:

            quantity = details.get("quantity")
            unit_price = details.get("unit_price")
            discount = float(details.get("discount"))
            subtotal = float(quantity) * float(unit_price)
            iva = float(subtotal) * float(tasa_iva)
            tasa_iva_witheld = details.get("iva_amount_withheld")
            tasa_iva_ieps = details.get("ieps_amount")
            iva_ieps = float(subtotal) * float(tasa_iva_ieps)
            iva_witheld = float(tasa_iva_witheld) * float(subtotal)
            total = (
                ((float(subtotal) + float(iva)) - discount) - iva_witheld
            ) + iva_ieps
            invoice_detail_id = details.get("invoice_detail_id")

            detail = InvoiceDetails(
                created_by=email,
                updated_by=email,
                invoice_id=invoice_id,
                invoice_detail_id=invoice_detail_id,
                numero_identificacion=1,
                quantity=quantity,
                unit_price=unit_price,
                subtotal=subtotal,
                total=total,
                cat_claveunidad_sat_id=details.get("cat_claveunidad_sat_id"),
                cat_producto_servicio_id=details.get("cat_producto_servicio_id"),
                description=details.get("description"),
                cuenta_predial_numero=details.get("cuenta_predial_numero"),
                objeto_impuesto=details.get("objeto_impuesto"),
                discount=discount,
                iva_amount=iva,
                iva_amount_withheld=iva_witheld,
                withheld_iva_cat_taxes_id=details.get("withheld_iva_cat_taxes_id"),
                ieps_amount=iva_ieps,
                ieps_cat_taxes_id=details.get("ieps_cat_taxes_id"),
            )
            repository.insert(detail)
            if details.get("flight_plan"):
                flight_plane_create(
                    details.get("flight_plan"),
                    email,
                    invoice_id,
                    detail,
                    iva,
                    exchange_rate,
                    repository,
                )

            a_cuenta_terceros = details.get("invoice_cuenta_terceros")

            if a_cuenta_terceros:
                invoice_cuenta_terceros(
                    a_cuenta_terceros, invoice_id, detail.invoice_detail_id, repository
                )
        return Ok(True)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")


def invoice_classification_insert(data, invoice_id, repository):
    try:
        if validate_invoice_classification(data):
            data.invoice_id = invoice_id
            data.created_by = USER_ACTIONS
            data.updated_by = USER_ACTIONS
            repository.insert(data)
        return Ok(True)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")


def invoice_cuenta_terceros(data, invoice_id, invoice_detail_id, repository):

    try:
        if validate_cuenta_terceros(data):
            cuenta_tercero = InvoiceCuentaTerceros(**data)

            cuenta_tercero.invoice_id = invoice_id
            cuenta_tercero.invoice_detail_id = invoice_detail_id
            cuenta_tercero.created_by = USER_ACTIONS
            cuenta_tercero.updated_by = USER_ACTIONS

            repository.insert(cuenta_tercero)

        return Ok(True)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")


@register_action("billing-collect.invoice.list.in")
def invoices_list(data, context):
    try:
        with SessionManager() as session_manager:
            repository = InvoiceRepository(Invoices, session_manager)
            filter = FilterBilling(**data)
            if filter.action_type == "credit_notes_filtered":
                return Ok(repository.get_invoices_for_credit_notes(filter))

        return Ok(repository.get_invoices_by_filters(filter))

    except IntegrityError as e:
        logger.error( f"Error de integridad de datos: {e}", stack_info=True, exc_info=True)
        return Err(ErrorCode.ERROR_INTEGRITY.value)


@register_action("billing-collect.status-by-object.list.in")
def status_by_object_list(data, context):
    try:
        with SessionManager() as session_manager:
            repository = CatObjectRepository(ObjectStatus, session_manager)
            filter = FilterStatusByObject(**data)

        return Ok(repository.get_status_by_objects(filter))

    except IntegrityError as e:
        logger.error( f"Error de integridad de datos: {e}", stack_info=True, exc_info=True)
        return Err(ErrorCode.ERROR_INTEGRITY.value)

@register_action("billing-collect.invoice-detail.list.in")
def invoice_detail_list_by_invoice_id(data, context):
    invoice_id = 0
    for item in data.get("invoice"):
        invoice_id = item.get("invoice_id")
    try:
        with SessionManager() as session_manager:
            repository = InvoiceRepository(InvoiceDetails, session_manager)
            results = repository.get_invoice_detail_by_invoice_id(invoice_id)

            formatted_results = [
                replace_to_str(
                    {column: getattr(result, column) for column in result._fields}
                )
                for result in results
            ]

        return Ok(formatted_results)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")


@register_action("billing-collect.object-status.get.in")
def get_object_status_id(data, context):
    try:
        with SessionManager() as session_manager:
            repository = InvoiceRepository(Invoices, session_manager)

            results = repository.get_object_status_ids()

            results = [replace_to_str(data) for data in results]

            return Ok(results)
    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")


@register_action("billing-collect.relatioship-invoice-cfdi.search.in")
def get_invoice_relationship_search_cfdi(filter, context):
    try:
        event = context["event"]

        if(not(
            filter.get("date_invoice_init") and 
            filter.get("date_invoice_end") and
            filter.get("customer_id") and
            filter.get("company_id") and 
            filter.get("subsidiary_id")
        )):
            return Err(ErrorCode.MISSING_ARGUMENTS.value)

        filter["date_invoice_init"] = datetime.strptime(
            filter["date_invoice_init"], "%d/%m/%Y"
        ).date()
        filter["date_invoice_end"] = datetime.strptime(
            filter["date_invoice_end"], "%d/%m/%Y"
        ).date()

        filters = FilterInvoiceForCFDIRelationship(**filter)

        with SessionManager() as session_manager:
            invoice_repo = InvoiceRepository(Invoices, session_manager)

            results = invoice_repo.get_relationship_cfdi_filter(filters)

            return Ok(results)
        
    except Exception as e:
        logger.error(f"Error executing action {event}: {e}", exc_info=True)
        return Err(ErrorCode.INVALID_DATA)


@register_action("billing-collect.policy-by-clasification.search.in")
def get_policy_name_by_classification(_filterpolicybyclassification, context):
    filters = FilterPolicyByClassification(**_filterpolicybyclassification)
    with SessionManager() as session_manager:
        invoice_repo = InvoiceRepository(PolicySetup, session_manager)
        filter_results = invoice_repo.get_policy_name_by_classification(filters)

        return Ok(filter_results)
    
@register_action("billing-collect.flat-fee.get.in")
def get_flat_fees(data, context):
    with SessionManager() as session_manager:
        invoice_repository = InvoiceRepository(Invoices, session_manager)

        if(not(
            data.get("date_init") and 
            data.get("date_end") and
            data.get("customer_id") and
            data.get("company_id")
        )):
            return Err(ErrorCode.MISSING_ARGUMENTS.value)
        
        results = invoice_repository.get_flat_fees(FilterBilling(**data))
        formatted_results = [
                replace_to_str(
                    {column: getattr(result, column) for column in result._fields}
                )
                for result in results
            ]
        
        return Ok(formatted_results)