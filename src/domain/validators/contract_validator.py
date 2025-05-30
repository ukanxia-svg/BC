

from decimal import Decimal

class ContractValidator:
    
    @staticmethod
    def validate_balance_contract(contract: dict, amount_to_bill: Decimal, releasable_amount: Decimal = Decimal(0)) -> bool:
        """
        Valida si un contrato tiene saldo disponible para facturar el amount_to_bill dado.
        
        Args:
            contract (dict): Diccionario con datos del contrato (debe incluir contract_amount, invoiced_amount, etc.)
            amount_to_bill (Decimal): Monto que se quiere facturar.
            releasable_amount (Decimal, optional): Monto liberado de facturas relacionadas. Default = 0.
        
        Returns:
            bool: True si hay saldo suficiente, False si no hay saldo.
        """
        contract_amount = Decimal(contract.get("contract_amount", 0))
        invoiced_amount = Decimal(contract.get("invoiced_amount", 0))
        overbill_authorization = contract.get("overbill_authorization", False)
        overbill_amount = Decimal(contract.get("overbill_amount", 0))

        available_amount = contract_amount - invoiced_amount

        if overbill_authorization:
            available_amount += overbill_amount

        if releasable_amount:
            available_amount += releasable_amount

        return amount_to_bill <= available_amount
