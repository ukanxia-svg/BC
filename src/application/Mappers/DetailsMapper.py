

from decimal import Decimal
from domain.entities2.Invoices.InvoiceDetailsEntity import InvoiceDetails


def map_to_detail(detail: dict):
      quantity = Decimal(detail.get("quantity", "0"))
      unit_price = Decimal(detail.get("unit_price", "0"))
      gross_subtotal = quantity * unit_price
      
	  # actualizar el diccionario detail con los nuevos valores
      detail.update({
            "subtotal": str(gross_subtotal.quantize(Decimal("0.01"))),
	  })
      
      return InvoiceDetails.from_dict(detail)

