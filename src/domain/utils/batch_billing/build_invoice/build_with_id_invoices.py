import json

from uuid_extensions import uuid7


def build_with_id_invoices():
    data = {
        "system_id": 1,
        "headerInvoiceData": {
            "riEmisor": "500",  # OK
            "cliente_id": "01910b38-d95c-77b9-a8b3-db93c10b7383",  # OK
            "direccion_id": "01910af5-db33-7456-9fc2-22b257616c4a",  # OK
            "razonsocial_id": "01911100-0273-7c35-aa6f-a26bf70c8238",  # OK
            "observaciones": "SERVICIOS DE system_id",
            "usocfdi_id": "01905be0-bdf1-77fe-8b01-2f503ce11e6b",  # OK
            "regimenfiscal_id": "019051fc-8697-7f22-949c-b78f9af6fcf0",  # OK
            "metodopago_id": "9a195059-f324-4753-bf8f-f638c83ffb7a",  # OK
            "formapago_id": "01905bd5-9692-7b48-9528-1d95fb8e3474",
            "centrocostos": "3030",  # ?????
            "subsidiary_id": "019055d0-7a3c-7972-87f3-b52706b4fc67",#OK
            "igYear": 2024,
            "igPeriodicidad_id": "019051f9-78f6-7f02-b583-dd614ca9e717",  # OK
            "igMonth_id": "019051ec-b99a-7100-855a-4090c1cbab51",  # OK
            "areanegocio_id": "",  # ??????
            "contrato_id": "",  # ???
            "usuarioSol": "Usuario system_id",
            "tasaIva_id": "01905718-6b15-725a-b29d-88ff9fb8fe7e",  # ok
            "poliza_id": "98acb643-ecc4-4e4d-a648-bdb74e4c613d"
        },
        "detailInvoiceData": [
            {
                "concepto": "Concepto",
                "cantidad": 1,
                "preciounitario": 1,
                "descuento": 0,
                "producto_id": "019055bb-569b-77a2-9e99-90ce621b9f16",  # Ok
                "medida_id": "01905733-3b4f-75c8-97fa-90e780b57a1c",  # OK
                "centrocostos": 0,
                "tasaIeps_id": "",  # ???
                "caRfc": "",
                "caRazonsocial": "",
                "caRegimenfiscal": "019051fc-8697-7f22-949c-b78f9af6fcf0 ",
                "caCp": "64410"
            }
        ],
        "relations": {
            "retationtype_id": "fdec89cc-dd6d-4abe-8cb1-8b482b9011c5",
            "invoices": [
                "dependiendo el tipo va el uuid de la factura timbrada"
            ]
        }
    }
    data = convert_invoice_data(data)
    print('XD demo', data)

    return data


def convert_invoice_data(original_request):
    header = original_request.get("headerInvoiceData", {})
    details = original_request.get("detailInvoiceData", [])
    relations = original_request.get("relations", {})

    total = sum(detail.get("cantidad", 0) * detail.get("preciounitario", 0) for detail in details)
    subTotal = sum(detail.get("preciounitario", 0) for detail in details)
    tax_value = ""

    invoice = {
        "invoice_id": str(uuid7()),
        "total": str(total),
        "subTotal": str(subTotal),
        "exchange_rate": "",
        "observations": header.get("observaciones", ""),
        "cat_moneda_sat_id": "019051dd-46b9-72db-b1d1-8228f09c9c71",
        "moneda_value": "",
        "IVA": header.get("tasaIva_id", ""),
        "tax_number": str(tax_value),
        "tax_value": str(tax_value),
        "iva_cat_taxes_id": header.get("tasaIva_id", ""),
        "discount": "",
        "cat_formapago_sat_id": header.get("formapago_id", ""),
        "forma_pago_value": "",
        "cat_metodopago_sat_id": header.get("metodopago_id", ""),
        "metodo_pago_value": "",
        "company_id": header.get("riEmisor", ""),
        "subsidiary_id": header.get("subsidiary_id", ""),
        "product_id": "",
        "regimen_fiscal_emisor_value": header.get("regimenfiscal_id", ""),
        "cost_center": header.get("centrocostos", ""),
        "general_public": {
            "general_public_id": str(uuid7()),
            "cat_meses_sat_id": header.get("igMonth_id", ""),
            "meses_value": "",
            "cat_periodicidad_sat_id": header.get("igPeriodicidad_id", ""),
            "perioricidad_value": "",
            "year": header.get("igYear", ""),
        },
        "related_cfdis": [],
        "invoice_fixed_data": {
            "invoice_fixed_data_id": str(uuid7()),
            "customer_id": header.get("cliente_id", ""),
            "customer_name_id": header.get("razonsocial_id", ""),
            "customer_address_id": header.get("direccion_id", ""),
            "cat_usocfdi_sat_id": header.get("usocfdi_id", ""),
            "usocfdi_sat": "",
            "cat_regimenfiscal_sat_id": header.get("regimenfiscal_id", ""),
            "regimen_fiscal_value": "",
            "short_name": "",
            "rfc": "",
            "name": "",
            "locality": "",
            "cie_sap": "",
            "borough": "",
            "state": "",
            "street": "",
            "neighborhood": "",
            "domicilio": "",
            "cp": "",
            "outdoor_number": "",
            "indoor_number": "",
            "country": "",
        },
        "invoice_details": [
            {
                "invoice_detail_id": str(uuid7()),
                "objeto_impuesto": "",
                "description": detail.get("concepto", ""),
                "cuenta_predial_numero": "",
                "quantity": str(detail.get("cantidad", "")),
                "unit_price": str(detail.get("preciounitario", "")),
                "cat_claveunidad_sat_id": detail.get("medida_id", ""),
                "clave_unidad_value": "",
                "cat_producto_servicio_id": detail.get("producto_id", ""),
                "producto_servicio_value": "",
                "producto_servicio_descripcion_value": "",
                "discount": str(detail.get("descuento", "")),
                "withheld_iva_cat_taxes_id": "",
                "iva_amount_withheld": "",
                "ieps_cat_taxes_id": detail.get("tasaIeps_id", ""),
                "ieps_amount": "",
                "decimals": "",
                "invoice_cuenta_terceros": {
                    "invoice_cuenta_terceros_id": str(uuid7()),
                    "rfc": detail.get("caRfc", ""),
                    "name": detail.get("caRazonsocial", ""),
                    "cp": detail.get("caCp", ""),
                    "address": "",
                    "cat_regimenfiscal_sat_id": detail.get("caRegimenfiscal", ""),
                    "regimen_fiscal_tercero_value": ""
                }
            } for detail in details
        ],
        "invoice_classification": {
            "invoice_classification_id": str(uuid7()),
            "cat_invoice_type_id": "",
            "cat_invoice_subcategory_id": "",
            "cat_invoice_operation_class_id": "",
            "cat_payment_invoice_id": ""
        }
    }

    return json.dumps({"invoice": [invoice]}, indent=4)
