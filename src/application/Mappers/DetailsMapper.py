from datetime import datetime
from decimal import Decimal
from domain.aggregates.InvoiceAggregate import InvoiceAggregate
from domain.entities2.Invoices.AddendasEntity import RegistersAddendasDetails
from domain.entities2.Invoices.FlightPlanEntity import FlightPlan
from domain.entities2.Invoices.InvoiceCuentaTercerosEntity import InvoiceCuentaTerceros
from domain.entities2.Invoices.InvoiceDetailsEntity import InvoiceDetails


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
        if 'flight_date' in flight_plan and flight_plan['flight_date']:
            date_value = flight_plan['flight_date']
            
            if isinstance(date_value, str):
                try:
                    flight_plan['flight_date'] = datetime.strptime(date_value, '%d-%m-%Y').date()
                except ValueError:
                    try:
                        flight_plan['flight_date'] = datetime.strptime(date_value, '%Y-%m-%d').date()
                    except ValueError:
                        try:
                            flight_plan['flight_date'] = datetime.strptime(date_value, '%d/%m/%Y').date()
                        except ValueError:
                            flight_plan['flight_date'] = None
        
        flight = FlightPlan.from_dict(flight_plan)
        flight.created_by = aggregate.invoice.created_by
        aggregate.flight_plan = flight
		  
      
      detail.update({
          "subtotal": str(gross_subtotal.quantize(Decimal("0.01"))),
           "created_by": aggregate.invoice.created_by,
           "fee_ieps": detail.get("ieps_amount", "0.00"),
           "fee_iva_withheld": detail.get("iva_amount_withheld", "0.00"),
      })
      
      return InvoiceDetails.from_dict(detail)

