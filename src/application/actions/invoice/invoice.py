import json
import logging
import pendulum
from datetime import datetime, timedelta
from domain.repositories.manager import RepositoryManager
from decimal import Decimal
from uuid_extensions import uuid7
from domain.utils.constants import ErrorCode
from result import Ok, Err
from domain.utils.constants import TZ, Information
from domain.utils.replace_to_str import replace_to_str
from infrastructure.session_manager import SessionManager
from domain.repositories.invoice.invoice_repository import InvoiceRepository
from domain.entities.invoice.invoices import Invoices
from domain.entities.catalogs.cat_sansa_airplanes import CatSansaAirplanes
from domain.entities.catalogs.cat_sansa_rates import CatSansaRates
from domain.entities.invoice.invoice_details import InvoiceDetails
from domain.entities.invoice.invoice_fix_data import InvoiceFixData
from domain.entities.invoice.general_public import GeneralPublic
from domain.entities.invoice.flight_plan import FlightPlan
from application.actions.custom_action import register_action

logger = logging.getLogger(__name__)

@register_action("billing-collect-invoice-create-in")
def invoice_created(data, context):
    
    with SessionManager() as session_manager:
        repository = InvoiceRepository(Invoices, session_manager)

        for global_invoice in data.get("invoice"):
            data_invoice = Invoices(**global_invoice)
            data_invoice_fixed = InvoiceFixData(
                **global_invoice.get("invoice_fixed_data")
            )
            
            data_general_public = GeneralPublic(**global_invoice.get("general_public"))
            data_invoice_details = global_invoice.get("invoice_details")

            user_actions = "MJTH"
            try:
                data_invoice.customer_id = data_invoice_fixed.customer_id
                data_invoice.date_invoice = pendulum.now(tz=TZ)
                data_invoice.date_create = pendulum.now(tz=TZ)
                data_invoice.date_upgrade = pendulum.now(tz=TZ)
                data_invoice.is_electronic = True
                data_invoice.created_by = user_actions
                data_invoice.updated_by = user_actions

                subtotal = Decimal(0.0)
                total = Decimal(0.0)
                iva = Decimal(0.0)
                tasa_iva = global_invoice.get("IVA")
                tasa_iva = float(tasa_iva)

                if data_invoice_details:
                    # dta_test = json.dumps(data_invoice_details, indent=2)
                    # print(dta_test)
                    if invoices_details_insert(
                        data_invoice_details, data_invoice.invoice_id, repository
                    ):
                        for details in data_invoice_details:
                            detail_quantity = details.get("quantity")
                            detail_unit_price = details.get("unit_price")
                            detail_subtotal = Decimal(detail_quantity) * Decimal(
                                detail_unit_price
                            )
                            subtotal += detail_subtotal

                iva = float(subtotal) * tasa_iva
                total = float(iva) + float(tasa_iva)
                data_invoice.subtotal = str(float(subtotal))
                data_invoice.total = str(float(total))
                data_invoice.iva_amount = str(float(iva))
                repository.insert(data_invoice)
                data_invoice_fixed.domicilio = "DOMICILIO HARDCODEAD_BO"
                data_invoice_fixed.created_by = user_actions
                data_invoice_fixed.updated_by = user_actions
                data_general_public.created_by = user_actions
                data_general_public.updated_by = user_actions
                repository.insert(data_invoice_fixed)
                repository.insert(data_general_public)
                
                return Ok("invoice created successful")
            except Exception as e:
                return Err(f"Unexpected error: {str(e)}")

def flight_plane_create(data, invoice_id, detail: InvoiceDetails, iva, repository):
    data_flight_plan = FlightPlan(**data)
    data_cat_sansa_airplane = CatSansaAirplanes(**data.get("cat_sansa_airplanes"))
    data_cat_sansa_rates = CatSansaRates(**data.get("cat_sansa_airplanes").get("cat_sansa_rates"))

    # SE OBTIENEN LOS VALORES
    fact_flight_date = data_flight_plan.flight_date
    fact_arrival_hour = datetime.strptime(fact_flight_date + ' ' + data_flight_plan.arrival_hour, "%Y-%m-%d %H:%M")
    fact_checkin_hour = datetime.strptime(fact_flight_date+ ' ' + data_flight_plan.checkin_hour, "%Y-%m-%d %H:%M")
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

    # HACIENDO LOS CALCULOS
    total_minuts = hour_rate/60
    if fact_arrival_hour < fact_checkin_hour:
        fact_arrival_hour += timedelta(days=1)
    
    fact_diferencia = fact_arrival_hour - fact_checkin_hour
    fact_diferencia_minutes = fact_diferencia.total_seconds() / 60
    

    sum_total_minuts = fact_diferencia_minutes + fact_await_time_minuts
    amount_minuts_flight = fact_diferencia_minutes*total_minuts
    amount_await_minutes = fact_await_time_minuts*fact_hour_delay
    amount_baggage_kg = fact_baggage_kg*fact_weight
    amount_overnight = fact_overnight*fact_rate_overnight
    amount_luggage = fact_baggage_pieces*fact_luggage
    amount_subtotal =  (amount_minuts_flight + amount_await_minutes + amount_baggage_kg + amount_luggage + amount_overnight) - float(fact_discount)
    amount_iva = amount_subtotal*0.16
    amount_total = amount_subtotal + amount_iva
    
    user_actions = "JESS"
    try:
        # FLIGHT PLAN
        data_flight_plan.flight_plan_id = uuid7()
        data_flight_plan.invoice_id = invoice_id
        data_flight_plan.invoice_detail_id = detail.invoice_detail_id
        detail.subtotal = amount_subtotal
        detail.total = amount_total
        amount_iva = iva
        data_flight_plan.created_by = user_actions
        data_flight_plan.updated_by = user_actions  
        repository.insert(data_flight_plan)
        
        # CAT SANSA AIRPLANE
        data_cat_sansa_airplane.created_by = user_actions
        data_cat_sansa_airplane.updated_by = user_actions
        repository.insert(data_cat_sansa_airplane)

        # CAT SANSA RATES
        data_cat_sansa_rates.created_by = user_actions
        data_cat_sansa_rates.updated_by = user_actions
        repository.insert(data_cat_sansa_rates)

        return Ok("Flight Plan created successful")
    except Exception as e:
        print(f"HOALALAL {e}")
        return Err(ErrorCode.EVENT_NOT_FOUND.value)

def invoices_details_insert(data, invoice_id, repository):
    try:
        user_actions = "MJTH"
        for details in data:
            
            quantity = details.get("quantity")
            unit_price = details.get("unit_price")
            subtotal = float(quantity) * float(unit_price)
            iva = float(subtotal)
            total = float(subtotal) + float(iva)
            
            #data_flight_plan = FlightPlan(**details.get("flight_plan"))
            
            detail = InvoiceDetails(
                created_by=user_actions,
                updated_by=user_actions,
                invoice_id=invoice_id,
                invoice_detail_id=uuid7(),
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
            )
            repository.insert(detail)
            
            if (details.get("flight_plan")):
                flight_plane_create(details.get("flight_plan"), invoice_id, detail, iva, repository)
        return True
    except Exception as e:
        logging.debug(f"Error {e}")
        print(f"Imprimiendo error {e}")
        return Err("Unexpected error: {str(e)}")


# @register_action("billing-collect-invoice-list-in")
# def invoices_list(data, context):
#     try:
#         with SessionManager() as session_manager:
#             repository = InvoiceRepository(Invoices, session_manager)
#             results = repository.get_invoices_base_all()

#             formatted_results = [
#                 replace_to_str(
#                     {column: getattr(result, column) for column in result._fields}
#                 )
#                 for result in results
#             ]
#         return Ok(formatted_results)
#     except Exception as e:
#         return Err(f"Unexpected error: {str(e)}")
