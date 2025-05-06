

from decimal import Decimal
from domain.entities2.Invoices.InvoiceCuentaTercerosEntity import InvoiceCuentaTerceros
from domain.entities2.Invoices.InvoiceDetailsEntity import InvoiceDetails


def map_to_detail(detail: dict):
      quantity = Decimal(detail.get("quantity", "0"))
      unit_price = Decimal(detail.get("unit_price", "0"))
      cuenta_tercero_data = detail.get("invoice_cuenta_terceros")
      gross_subtotal = quantity * unit_price
      
      if cuenta_tercero_data:
          cuenta_tercero.update({
               "invoice_id": detail.get("invoice_id"),
               "invoice_detail_id": detail.get("invoice_detail_id"),
		  })
          cuenta_tercero = InvoiceCuentaTerceros.from_dict(cuenta_tercero_data)
          detail.update({
			  "invoice_cuenta_terceros": cuenta_tercero,
		  })
      
      # actualizar el diccionario detail con los nuevos valores
      detail.update({
          "subtotal": str(gross_subtotal.quantize(Decimal("0.01"))),
      })
      
      return InvoiceDetails.from_dict(detail)

