from typing import List, Dict
from decimal import Decimal
from domain.entities2.strategies.taxes.IVAStrategy import IVAStrategy
from domain.entities2.strategies.taxes.IEPSStrategy import IEPSStrategy
from domain.entities2.strategies.taxes.WithheldVATStrategy import WithheldVATStrategy

class TaxStrategyFactory:
	@staticmethod
	def get_strategies(item: Dict, base_amount: Decimal) -> List[Dict[str, Decimal]]:
		taxes = []

		if "tax_number" in item and Decimal(item["tax_number"]) > 0:
			iva_strategy = IVAStrategy()
			taxes.append({
				"type": "iva",
				"amount": iva_strategy.calculate_tax(base_amount, Decimal(item["tax_number"]))
			})

		if "ieps_amount" in item and Decimal(item["ieps_amount"]) > 0:
			ieps_strategy = IEPSStrategy()
			taxes.append({
				"type": "ieps",
				"amount": ieps_strategy.calculate_tax(base_amount, Decimal(item["ieps_amount"]))
			})

		if "iva_amount_withheld" in item and Decimal(item["iva_amount_withheld"]) > 0:
			withheld_strategy = WithheldVATStrategy()
			taxes.append({
				"type": "iva_withheld",
				"amount": withheld_strategy.calculate_tax(base_amount, Decimal(item["iva_amount_withheld"]))
			})

		return taxes
