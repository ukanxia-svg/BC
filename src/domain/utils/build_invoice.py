import json
from uuid_extensions import uuid7
from domain.utils.business_constants import Business_constants

def build_invoice_data(records):
    invoice_data = []

    for record in records:
        try:
            if not record.get("BatchInvoiceDetailData"):
                raise ValueError("No hay datos de detalles de factura")

            tasa_iva = float(record.get("TASA_IVA", 0)) if record.get("TASA_IVA") else 0
            subTotal = sum(
                float(detail.get("CANTIDAD", 0)) * float(detail.get("PRECIOUNITARIO", 0))
                for detail in record.get("BatchInvoiceDetailData", [])
            )

            total = 0
            for detail in record.get("BatchInvoiceDetailData", []):
                precio_unitario = float(detail.get("PRECIOUNITARIO", 0))
                cantidad = float(detail.get("CANTIDAD", 0))
                descuento = float(detail.get("DESCUENTO", 0))  # Se considera el descuento
                subtotal_linea = cantidad * precio_unitario - descuento

                iva_linea = subtotal_linea * tasa_iva
                total += subtotal_linea + iva_linea

            tax_value = subTotal * tasa_iva

            invoice_id = str(uuid7())
            general_public = {
                "general_public_id": str(uuid7()),
                "cat_meses_sat_id": "",
                "meses_value": record.get("IO_MONTH", ""),
                "cat_periodicidad_sat_id": "",
                "perioricidad_value": record.get("IO_PERIODICIDAD", ""),
                "year": record.get("IO_YEAR", ""),
                "cat_document_type_id": '019051c3-b390-7e3a-bf88-1eb4b8bd424d'
            } if record.get("RFC") == Business_constants.RFC_GENERAL_PUBLIC else {}


            contracts = []
            if record.get("CONTRATO"):
                contracts = [
                    {
                        "contract_invoice_id": str(uuid7()),
                        "invoice_id": invoice_id,
                        "contract_id": record.get("CONTRATO"),
                        "amount_to_bill": subTotal,
                        "percentage": 100,
                        "total_amount": total,
                        "subtotal_amount": subTotal,
                        "object_status_id": ""
                    }
                ]

            invoice = {
                "invoice_id": invoice_id,
                "total": str(total),
                "customer_id":  record.get("customer_id", ""),
                "subtotal": str(subTotal),
                "exchange_rate": record.get("TIPOCAMBIO", ""),
                "observations": record.get("OBSERVACIONES", ""),
                "cat_moneda_sat_id": "",
                "moneda_value": record.get("MONEDA", ""),
                "IVA": record.get("IVA", ""),
                "tax_number": str(tasa_iva),
                "tax_value": str(tax_value),
                "discount": record.get("DESCUENTO", ""),
                "cat_formapago_sat_id": "",
                "forma_pago_value": record.get("FORMA", ""),
                "cat_metodopago_sat_id": "",
                "metodo_pago_value": record.get("MPAGO", ""),
                "company_id": record.get("RI", ""),
                "subsidiary_id": "019055d0-7a3c-7972-87f3-b52706b4fc67",
                "product_id": None,
                "regimen_fiscal_emisor_value": "",
                "cost_center": record.get("CC", ""),
                "general_public": general_public,
                "related_cfdis": [
                    {
                        "cfdi_relationship_id": str(uuid7()),
                        "document_id": invoice_id,
                        "related_document_id": record.get("UUID", None),
                        "cat_document_type_id": '019051c3-b390-7e3a-bf88-1eb4b8bd424d',  # Factura
                        "cat_tiporelacion_sat_id": record.get("TIPORELACION", None),
                        "is_cancellation": "true"
                    }
                ],
                "invoice_fixed_data": {
                    "invoice_fixed_data_id": str(uuid7()),
                    "customer_id": "",
                    "customer_name_id": "",
                    "customer_address_id": "",
                    "cat_usocfdi_sat_id": "",
                    "usocfdi_sat": record.get("USO", ""),
                    "cat_regimenfiscal_sat_id": "",
                    "regimen_fiscal_value": "",
                    "short_name": record.get("ID", ""),
                    "rfc": record.get("RFC", ""),
                    "name": "",
                    "locality": "",
                    "cie_sap": "",
                    "borough": "",
                    "state": "",
                    "street": "",
                    "neighborhood": "",
                    "domicilio": "",
                    "cp": record.get("CP", ""),
                    "outdoor_number": "",
                    "indoor_number": "",
                    "country": "",
                },
                "invoice_details": [],
                "invoice_classification": {
                    "invoice_classification_id": str(uuid7()),
                    "cat_invoice_type_id": record.get("TIPOFACT", ""),
                    "cat_invoice_subcategory_id": record.get("SUBTIPOFACT", ""),
                    "cat_invoice_operation_class_id": record.get("CLASEOPERACION", ""),
                    "cat_payment_invoice_id": record.get("TIPOINGRESO", "")
                },
                "import_retained": {
                    "amount_retained": "5",
                    "type_retained": "millar"
                },
                "cat_serie_id": "",
                "serie_value": record.get("SERIE", ""),
                "requesting_user": record.get("SOLICITAFACT", ""),
                "contracts": contracts,
            }

            for child in record.get("BatchInvoiceDetailData", []):
                invoice_detail_id = str(uuid7())
                detail = {
                    "invoice_detail_id": invoice_detail_id,
                    "objeto_impuesto": "",
                    "description": child.get("CONCEPTO", ""),
                    "cuenta_predial_numero": child.get("CUENTAPREDIAL", ""),
                    "quantity": str(child.get("CANTIDAD", "")),
                    "unit_price": str(child.get("PRECIOUNITARIO", "")),
                    "cat_claveunidad_sat_id": "",
                    "clave_unidad_value": child.get("MEDIDA", ""),
                    "cat_producto_servicio_id": "",
                    "producto_servicio_value": child.get("PRODUCTO"),
                    "producto_servicio_descripcion_value": "",
                    "discount": str(child.get("DESCUENTO", "")),
                    "withheld_iva_cat_taxes_id": "",
                    "iva_amount_withheld": "",
                    "ieps_cat_taxes_id": "",
                    "ieps_amount": "",
                    "decimals": "",
                    "invoice_cuenta_terceros": {
                        "invoice_cuenta_terceros_id": str(uuid7()),
                        "invoice_id": invoice_id,
                        "invoice_detail_id": invoice_detail_id,
                        "rfc": record.get("RFC_CA", ""),
                        "name": record.get("RAZON_CA", ""),
                        "cp": record.get("CP_CA", ""),
                        "address": "",
                        "cat_regimenfiscal_sat_id": "",
                        "regimen_fiscal_tercero_value": record.get("REGIMEN_CA", "")
                    }
                }

                invoice["invoice_details"].append(detail)

            invoice_data.append(invoice)

        except Exception as e:
            print(f"Error al procesar el record: {record.get('ID', 'sin ID')}. Error: {e}")

    return json.dumps({"invoice": invoice_data}, indent=4)
