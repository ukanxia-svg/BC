from decimal import Decimal
from logging import getLogger
from pendulum import from_format
from domain.aggregates.InvoiceAggregate import InvoiceAggregate
from domain.entities2.Invoices.AddendasEntity import RegistersAddendasDetails
from domain.entities2.Invoices.FlightPlanEntity import FlightPlan
from domain.entities2.Invoices.InvoiceCuentaTercerosEntity import InvoiceCuentaTerceros
from domain.entities2.Invoices.InvoiceDetailsEntity import InvoiceDetails
from domain.utils.constants import TZ

logger = getLogger(__name__)

def map_to_detail(detail: dict, aggregate: InvoiceAggregate):
      quantity = Decimal(detail.get("quantity", "0"))
      unit_price = Decimal(detail.get("unit_price", "0"))
      cuenta_tercero_data = detail.get("invoice_cuenta_terceros")
      registers_addendas_details = detail.get("registers_addendas_details", [])
      flight_plan = detail.get("flight_plan", {})
      gross_subtotal = quantity * unit_price
      
      if cuenta_tercero_data:
          cuenta_tercero = InvoiceCuentaTerceros.from_dict(cuenta_tercero_data)
          cuenta_tercero.invoice_id = aggregate.invoice.invoice_id
          cuenta_tercero.invoice_detail_id = detail.get("invoice_detail_id")
          cuenta_tercero.created_by = aggregate.invoice.created_by
          aggregate.invoice_cuenta_terceros.append(cuenta_tercero)
          detail.update({
              "invoice_cuenta_terceros": cuenta_tercero
          })
          
          
      if len(registers_addendas_details) > 0:
          for addenda_detail in registers_addendas_details:
              addenda = RegistersAddendasDetails.from_dict(addenda_detail)
              addenda.created_by = aggregate.invoice.created_by
              aggregate.addendas_details.append(addenda)
              
      if flight_plan:
            flight = FlightPlan.from_dict(flight_plan)
            if flight.flight_date and isinstance(flight.flight_date, str):
                try:
                    flight.flight_date = from_format(flight.flight_date, "DD-MM-YYYY", tz=TZ).start_of("day")
                except ValueError as e:
                    logger.error(f"Unexpected error: {str(e)}", exc_info=True, stack_info=True)
                    flight.flight_date = None
            flight.created_by = aggregate.invoice.created_by
            aggregate.flight_plan = flight
		  
      
      detail.update({
          "subtotal": str(gross_subtotal.quantize(Decimal("0.01"))),
           "created_by": aggregate.invoice.created_by,
           "fee_ieps": detail.get("ieps_amount", "0.00"),
           "fee_iva_withheld": detail.get("iva_amount_withheld", "0.00"),
           "local_tax_factor": detail.get("local_tax_factor", ""),
           "local_tax_fee": detail.get("local_tax_fee", "0"),
           "local_tax_type": detail.get("local_tax_type", ""),
      })
      
      return InvoiceDetails.from_dict(detail)

