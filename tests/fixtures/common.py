from datetime import datetime
from faker import Faker
from ds_protobus.protos.common import communication_pb2
from uuid_extensions import uuid7


def context_create(event):
    fake = Faker()

    context_dict = {
        "email": fake.email(),
        "event": event,
        "request_id": str(uuid7()),
    }
    return communication_pb2.Context(**context_dict)


def bank_deposit_create():
    faker = Faker()

    return {
        "ID": uuid7(),
        "Banco": "BBVA",
        "Compañia_SAP": "0510",
        "Concepto": "Pruebas de pago",
        "Cuenta_bancaria": "12345678",
        "Cuenta_puente": "10101010155",
        "Fecha_pago": datetime.now(),
        "Folio_SET": "123",
        "Forma_de_pago": "EFECTIVO",
        "Importe": 100,
        "Moneda": "MXN",
        "Clave_Referenciada": None,
        "RFC_RECEPTOR": None,
        "BANCO_RECEPTOR": None,
        "Referencia": "0000081",
        "Cta_Puente": "10101010155",
        "Cta_Bancaria": "12345678",
    }


def payment_create():
    return {
        "payment_id": uuid7(),
        "customer_id": "59fcec33-4351-4af2-a441-3a115ead7a35",
        "subsidiary_id": "a74758dd-88a0-42a5-bfc9-582b3a551638",
        "total_amount": 116,
        "subtotal_amount": 100,
        "cat_tax_id": "9799bd2e-1857-4cdc-8009-9f0dd8cf94cf",
        "tax_amount": 16,
        "financial_expense": 10,
        "bank_account": "123456789",
        "bank_link": "10101010155",
        "cat_formapago_sat_id": "ed606f4e-3d65-4df3-8e65-7350adcd237f",
        "cat_banking_institutions_id": "454ee84f-8aae-412a-adca-966bd7705f99",
        "cat_moneda_sat_id": "61267781-ca72-483a-85a3-7639298bf9cc",
        "customers_reference_key": "369852147",
        "reference_bankfeed": "00000084",
        "object_status_id": "0a8e3249-a057-4812-bf91-a9accb5f79a7",
        "created_by": "SAMP",
        "serial_number": "11111",
        "description": "Se inserta el pago de prueba",
        "created_at": datetime.now(),
        "updated_at": datetime.now(),
        "updated_by": "SAMP",
    }


def list_payment():
    return {
        "page": None,
        "max_rows": None,
        "field_order": None,
        "customer_id": "59fcec33-4351-4af2-a441-3a115ead7a35",
        "company_id": None,
        "date_init": "01/02/2024",
        "date_end": "05/03/2024",
        "reference_bankfeed": None,
    }


def update_customer_payment():
    return {
        "associate": 1,
        "payment_id": "3405581d-087a-4f2a-a934-5e43d51fea0c",
        "customer_id": "59fcec33-4351-4af2-a441-3a115ead7a35",
        "cat_tax_id": "9799bd2e-1857-4cdc-8009-9f0dd8cf94cf",
        "financial_expense": 10,
    }


def generate_uuid():
    return uuid7()


def generate_invoice_classification():
    return {
        "cat_invoice_type_id": "513aa2ca-f78f-440e-9d3b-eba3b152480b",
        "cat_invoice_subcategory_id": "ea58165a-4ca1-4deb-9150-2e08df930573",
        "cat_invoice_operation_class_id": "bf1b5425-aa15-422c-b389-bb8b2f3c9d2a",
        "cat_payment_invoice_id": "777cf836-5b8a-4559-85e4-615c32a6d6cd",
    }


def generate_invoice_classification():
    return {
        "cat_invoice_type_id": "513aa2ca-f78f-440e-9d3b-eba3b152480b",
        "cat_invoice_subcategory_id": "ea58165a-4ca1-4deb-9150-2e08df930573",
        "cat_invoice_operation_class_id": "bf1b5425-aa15-422c-b389-bb8b2f3c9d2a",
        "cat_payment_invoice_id": "777cf836-5b8a-4559-85e4-615c32a6d6cd",
    }


def generate_invoice_general_public(invoice_id):
    invoice_general_public_id = generate_uuid()
    return {
        "general_public_id": invoice_general_public_id,
        "document_id": invoice_id,
        "cat_meses_sat_id": "ddcdf3b5-0bfb-4473-b05a-69773ccb5b29",
        "meses_value": "08",
        "cat_periodicidad_sat_id": "f1dc56cc-f88e-4631-981d-96fa486de235",
        "perioricidad_value": "SEMANAL",
        "year": 2029,
    }


def generate_invoice_detail():
    invoice_detail = {
        "objeto_impuesto": "01",
        "description": "DESCRIPCIÓN DUMMY",
        "cuenta_predial_numero": "2312",
        "quantity": "1",
        "unit_price": "232.12",
        "cat_claveunidad_sat_id": "3c9983e8-01bc-4342-b561-4a59e3273099",
        "clave_unidad_value": "H87",
        "cat_producto_servicio_id": "4c48be51-50b4-4d24-9a67-aa94a9662b30",
        "producto_servicio_value": "86111602",
        "producto_servicio_descripcion_value": "SERVICIO",
        "discount": "0.0",
        "invoice_cuenta_terceros": {
            "rfc": "tohm980830t15",
            "name": "MISAEL J TOVAR TERCERO",
            "cp": "2343",
            "address": "av iman 30",
            "cat_regimenfiscal_sat_id": "a65b6712-8f85-4a5d-bfa3-f73401cf5d76",
        },
    }
    return invoice_detail


def generate_invoice_detail_with_flight_plan(invoice_id):
    flight_plan_id = generate_uuid()
    cat_sansa_airplane_id = generate_uuid()
    cat_sansa_rate_id = generate_uuid()
    invoice_detail = {
        "objeto_impuesto": "02",
        "description": "DESCRIPCIÓN DUMMY",
        "cuenta_predial_numero": "2312",
        "quantity": "2",
        "unit_price": "245.72",
        "cat_claveunidad_sat_id": "3c9983e8-01bc-4342-b561-4a59e3273099",
        "clave_unidad_value": "H87",
        "cat_producto_servicio_id": "4c48be51-50b4-4d24-9a67-aa94a9662b30",
        "producto_servicio_value": "86111602",
        "producto_servicio_descripcion_value": "SERVICIO",
        "discount": "0.0",
    }
    return invoice_detail


def generate_invoice_detail_with_flight_plan(invoice_id):
    flight_plan_id = generate_uuid()
    cat_sansa_airplane_id = generate_uuid()
    cat_sansa_rate_id = generate_uuid()
    invoice_detail = {
        "objeto_impuesto": "02",
        "description": "DESCRIPCIÓN DUMMY",
        "cuenta_predial_numero": "2312",
        "quantity": "2",
        "unit_price": "245.72",
        "cat_claveunidad_sat_id": "3c9983e8-01bc-4342-b561-4a59e3273099",
        "clave_unidad_value": "H87",
        "cat_producto_servicio_id": "4c48be51-50b4-4d24-9a67-aa94a9662b30",
        "producto_servicio_value": "86111602",
        "producto_servicio_descripcion_value": "SERVICIO",
        "discount": "0.0",
        "flight_plan": {
            "flight_plan_id": flight_plan_id,
            "invoice_id": invoice_id,
            "flight_date": "2024-04-12",
            "checkin_hour": "22:07",
            "arrival_hour": "15:00",
            "await_time": "01:00",
            "baggage_pieces": "3",
            "baggage_kg": "3",
            "overnight": "2",
            "cat_sansa_passenger_id": "b27191c5-682b-4967-8a06-24f18841bbbc",
            "cat_sansa_airplanes": {
                "cat_sansa_airplane_id": cat_sansa_airplane_id,
                "name": "GRUMAN",
                "register": "XA-TVA1",
                "fitted_maximum": "12",
                "cost_center": "0",
                "cat_sansa_tripulation_id": "3df205cf-a872-43f9-ab7e-dc203c209693",
                "cat_sansa_rates": {
                    "cat_sansa_rate_id": cat_sansa_rate_id,
                    "name": "AGUSTA A 109 E TARIFA NACIONAL",
                    "flight_hour": "4080",
                    "hour_delay": "0",
                    "discount": "0",
                    "luggage": "0",
                    "weight": "0",
                    "overnight": "0",
                    "cat_moneda_sat_id": "61267781-ca72-483a-85a3-7639298bf9cc",
                },
            },
            "cat_sansa_destiny_id": "1284b276-a61e-4453-b08e-61646a574ae0",
            "cat_sansa_origin_id": "89fc1065-761b-468d-b92b-ce3a56d3cf19",
        },
    }
    return invoice_detail


def generate_invoice_fixed_data(invoice_id):
    invoice_fixed_data_id = generate_uuid()
    return {
        "invoice_fixed_data_id": invoice_fixed_data_id,
        "invoice_id": invoice_id,
        "customer_id": "59fcec33-4351-4af2-a441-3a115ead7a35",
        "customer_name_id": "e159f4e8-e3a0-45c6-bd91-40d5aab96693",
        "customer_address_id": "f5171f33-308d-4f5a-b860-1bc8b9580d0a",
        "cat_usocfdi_sat_id": "3d1542a8-e5dd-4b78-9ca0-84a4745aba1e",
        "usocfdi_sat": "G01",
        "cat_regimenfiscal_sat_id": "8c2b1f8f-0b5a-4d62-a37d-36742a263701",
        "regimen_fiscal_value": "601",
        "short_name": "MITH30",
        "rfc": "XAXX010101000",
        "name": "MISAEL J TOVAR SA.CV",
        "locality": "SAHAGUN",
        "cie_sap": "231",
        "borough": "PACHUCA",
        "state": "HIDALGO",
        "street": "AV IMAN",
        "neighborhood": "DOXEY",
        "domicilio": "AV J MORELOS",
        "cp": "67887",
        "outdoor_number": "42",
        "indoor_number": "66",
        "country": "MEX",
    }


def generate_invoice():
    invoice_id = generate_uuid()
    invoice = {
        "invoice_id": invoice_id,
        "total": "0",
        "subTotal": "0",
        "exchange_rate": "1",
        "observations": "obvervación factura dummy",
        "cat_moneda_sat_id": "61267781-ca72-483a-85a3-7639298bf9cc",
        "moneda_value": "MXN",
        "IVA": "16.00",
        "tax_number": "c9ed36d9-23ba-40ea-bbab-55693acaf831",
        "tax_value": "0.16",
        "discount": "0.0",
        "cat_formapago_sat_id": "ed606f4e-3d65-4df3-8e65-7350adcd237f",
        "forma_pago_value": "03",
        "cat_metodopago_sat_id": "54f0c832-b4c6-4f54-a44f-1257eb9d7cfe",
        "metodo_pago_value": "PUE",
        "iva_cat_taxes_id": "66bdf1d6-736e-4877-8375-e9cd06b97825",
        "ieps_cat_taxes_id": "72824437-ba53-44fe-ab06-f37ee4023b04",
        "withheld_iva_cat_taxes_id": "08bf2186-7299-4eba-b43b-9a58303a289e",
        "company_id": "03ab1da6-92bf-43c9-8ba4-50e61bd22bd1",
        "subsidiary_id": "03ab1da6-92bf-43c9-8ba4-50e61bd22bd1",
        "product_id": "03ab1da6-92bf-43c9-8ba4-50e61bd22bd1",
        "iva_cat_taxes_id": "9799bd2e-1857-4cdc-8009-9f0dd8cf94cf",
        "ieps_cat_taxes_id": "c9ed36d9-23ba-40ea-bbab-55693acaf831",
        "withheld_iva_cat_taxes_id": "c9ed36d9-23ba-40ea-bbab-55693acaf831",
        "company_id": "ad2157f2-3f56-414b-90ac-ae4126021155",
        "regimen_fiscal_emisor_value": "623",
        "cost_center": "998272",
    }

    invoice["general_public"] = generate_invoice_general_public(invoice_id)
    invoice["invoice_fixed_data"] = generate_invoice_fixed_data(invoice_id)
    invoice["invoice_details"] = [
        generate_invoice_detail(),
        generate_invoice_detail(),
        generate_invoice_detail(),
        generate_invoice_detail(),
        generate_invoice_detail(),
        generate_invoice_detail(),
        generate_invoice_detail(),
        generate_invoice_detail(),
        generate_invoice_detail(),
        generate_invoice_detail(),
        generate_invoice_detail(),
        generate_invoice_detail(),
        generate_invoice_detail(),
        generate_invoice_detail(),
    ]
    invoice["invoice_classification"] = generate_invoice_classification()
    return {"invoice": [invoice]}


def invoice_create():
    fixture = generate_invoice()
    return fixture


def generate_credit_note_detail(credit_note_id):
    credit_note_detail_id = generate_uuid()
    return {
        "credit_note_detail_id": credit_note_detail_id,
        "credit_note_id": credit_note_id,
        "quantity": 2,
        "unit_price": 34,
        "subtotal": 68,
        "discount": 0,
        "tax_amount": 30,
        "ieps_amount": 20,
        "total": 118,
        "description": "Descripcion dummy",
        "cat_claveunidad_sat_id": "7705f740-9ce3-446d-b25a-fa320f3f258d",
        "cat_producto_servicio_id": "384e57d3-1cd5-4cea-ab5e-64274258b769",
        "tax_amount_withheld": 50,
    }


def generate_credit_note_fixed_data(credit_note_id):
    credit_note_fixed_data_id = generate_uuid()
    return {
        "credit_note_fixed_data_id": credit_note_fixed_data_id,
        "credit_note_id": credit_note_id,
        "customer_id": "3e78ed53-8b38-4c43-9f2f-07108ee6ba3b",
        "customer_name_id": "d525e0a1-7b07-46b0-acdf-06ffc4935dab",
        "customer_address_id": "95952f4b-57a8-482c-a9d7-284bc5a463f7",
        "cat_usocfdi_sat_id": "70134375-84df-4c63-86e4-37b8839a87a6",
        "usocfdi_sat": "G01",
        "cat_regimenfiscal_sat_id": "8558786f-ecb5-4b4e-a517-55cc7e218d9b",
        "regimen_fiscal_value": "601",
        "short_name": "MITH30",
        "rfc": "TOHM09823T65",
        "name": "MISAEL J TOVAR SA.CV",
        "locality": "SAHAGUN",
        "cie_sap": "231",
        "borough": "PACHUCA",
        "state": "HIDALGO",
        "street": "AV IMAN",
        "neighborhood": "DOXEY",
        "domicilio": "AV J MORELOS",
        "cp": "67887",
        "outdoor_number": "42",
        "indoor_number": "66",
        "country": "MEX",
    }


def generate_credit_note_invoice(credit_note_id):
    credit_note_invoice_id = generate_uuid()
    credit_note_invoice = {
        "credit_note_invoice_id": credit_note_invoice_id,
        "credit_note_id": credit_note_id,
        "invoice_id": "5e4febd5-0b7f-4356-b79c-e3765c92624a",
        "subtotal_related": 136,
        "tax_related": 21.76,
        "total_related": 157.76,
    }

    return credit_note_invoice


def generate_credit_note():
    credit_note_id = generate_uuid()
    credit_note = {
        "credit_note_id": credit_note_id,
        "customer_id": "3e78ed53-8b38-4c43-9f2f-07108ee6ba3b",
        "company_id": "f4c83379-c66c-4980-a261-dc56e50918ad",
        "subsidiary_id": "a1ad2eee-4ea2-4839-a1e7-fb0ffa5de9c1",
        "object_status_id": "c6cbfbe2-ca35-4473-bfc2-3d140a0a0987",
        "number": 100,
        "subtotal": 1230,
        "tax_amount": 80,
        "total": 1310,
        "moneda_sat_id": "9d846d2e-799d-4c03-a5a6-e9e3993a5529",
        "comments": "Sin comentarios",
        "tax_rate": 0.16,
    }
    credit_note["credit_note_fixed_data"] = generate_credit_note_fixed_data(
        credit_note_id
    )
    credit_note["credit_note_details"] = [
        generate_credit_note_detail(credit_note_id),
        generate_credit_note_detail(credit_note_id),
    ]
    credit_note["credit_note_invoices"] = [
        generate_credit_note_invoice(credit_note_id),
        generate_credit_note_invoice(credit_note_id),
    ]

    return credit_note


def Filter_Promissory_note():
    return {
        "customer_id": "",
        "company_id": "",
        "year": "",
        "contract_id": "",
        "date_init": "",
        "date_end": "",
    }
