import json
from uuid_extensions import uuid7




def build_invoice_data(records):
    invoice_data = []

    for record in records:
        total = sum(
            float(detail.get("CANTIDAD", 0)) * float(detail.get("PRECIOUNITARIO", 0))
            for detail in record.get("BatchInvoiceDetailData", [])
        )
        subTotal = sum(
            float(detail.get("PRECIOUNITARIO", 0))
            for detail in record.get("BatchInvoiceDetailData", [])
        )
        tax_value = subTotal * float(record.get("TASA_IVA", 0))

        invoice = {
            "invoice_id": str(uuid7()),
            "total": str(total),  # La suma de todos los totales de los detalles
            "subTotal": str(subTotal),  # La suma de todos los Subtotales de los detalles
            "exchange_rate": record.get("TIPOCAMBIO", ""),
            "observations": record.get("OBSERVACIONES", ""),
            "cat_moneda_sat_id": "",
            "moneda_value": record.get("MONEDA", ""),
            "IVA": record.get("IVA", ""),
            "tax_number": record.get("TASA_IVA", ""),
            "tax_value": str(tax_value),  # SUBTOTAL x TASA DE IVA
            "subsidiary_id": "",
            "product_id": "",
            "discount": record.get("DESCUENTO", ""),
            "cat_formapago_sat_id": "",
            "forma_pago_value": record.get("FORMA", ""),
            "cat_metodopago_sat_id": "",
            "metodo_pago_value": record.get("MPAGO", ""),
            "iva_cat_taxes_id": "",
            "ieps_cat_taxes_id": "",
            "withheld_iva_cat_taxes_id": "",
            "company_id": "",
            "regimen_fiscal_emisor_value":"",
            "cost_center": record.get("CC", ""),
            "import_retained": {
                "amount_retained": "",
                "type_retained": ""
            },
            "invoice_fixed_data": {
                "invoice_fixed_data_id":str(uuid7()),
                "customer_id": "",
                "customer_name_id": "",
                "customer_address_id": "",
                "cat_usocfdi_sat_id": "",
                "usocfdi_sat": record.get("USO", ""),
                "cat_regimenfiscal_sat_id": "",
                "regimen_fiscal_value":"",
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
            "general_public": {
                "general_public_id": "",
                "cat_meses_sat_id":"",
                "meses_value": "",
                "cat_periodicidad_sat_id":"",
                "perioricidad_value": "",
                "year": "",
            },
            "invoice_details": [],
            "invoice_classification": {
                "cat_invoice_type_id": record.get("TIPOFACT", ""),
                "cat_invoice_subcategory_id": record.get("SUBTIPOFACT", ""),
                "cat_invoice_operation_class_id": record.get("CLASEOPERACION", ""),
                "cat_payment_invoice_id":"",
            },
        }

        for child in record.get("BatchInvoiceDetailData", []):
            detail = {
                "invoice_detail_id": str(uuid7()),
                "objeto_impuesto": "01",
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
            }

            invoice["invoice_details"].append(detail)

        invoice_data.append(invoice)

    return json.dumps({"invoice": invoice_data}, indent=4)
