from dataclasses import dataclass
from typing import Optional

@dataclass
class InvoiceTaxesAggregate:
	ieps_tax_number: Optional[str] = None
	iva_tax_number: Optional[str] = None
	iva_withheld_tax_number: Optional[str] = None
	iva_amount_withheld: Optional[str] = None
	iva_amount: Optional[str] = None
	ieps_amount: Optional[str] = None
