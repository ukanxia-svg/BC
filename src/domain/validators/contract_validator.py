

from decimal import Decimal

class ContractValidator:
    
    @staticmethod
    def validate_balance_contract(contract: dict, amount_to_bill: Decimal, releasable_amount: Decimal = Decimal(0)) -> bool:
        """
        Valida si un contrato tiene saldo disponible para facturar el amount_to_bill dado,
        incluyendo monto liberado por CFDIs relacionados (sustitución).
        """
        contract_amount = Decimal(contract.get("contract_amount", 0))
        invoiced_amount = Decimal(contract.get("invoiced_amount", 0))
        overbill_authorization = contract.get("overbill_authorization", False)
        overbill_amount = Decimal(contract.get("overbill_amount", 0))

        saldo_disponible = contract_amount - invoiced_amount
        total_permitido = saldo_disponible + releasable_amount

        if overbill_authorization:
            total_permitido += overbill_amount

        # Regla clave: si el saldo del contrato es negativo y no hay autorización de sobrefactura,
        # solo se puede facturar hasta el monto liberado
        if saldo_disponible < 0 and not overbill_authorization:
            total_permitido = releasable_amount

        return amount_to_bill <= total_permitido


