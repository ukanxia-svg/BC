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
        "customer_id": "b794c6df-ed38-4301-b4da-21560807bef6",
        "subsidiary_id": "62d6a340-8326-4cbd-bdc1-1be3f156fec0",
        "total_amount": 116,
        "subtotal_amount": 100,
        "cat_tax_id": "4c94bc49-cc78-463d-8afc-e30acacc68eb",
        "tax_amount": 16,
        "financial_expense": 10,
        "bank_account": "123456789",
        "bank_link": "10101010155",
        "cat_formapago_sat_id": "9d5ab09b-254f-46fc-82f3-af510d39f9ea",
        "cat_banking_institutions_id": "0a7d7ff1-95b7-4b6a-9c2d-770b9e3a25ab",
        "cat_moneda_sat_id": "3e8d80cd-5526-4378-815b-b3dd7eaff918",
        "customers_reference_key": "369852147",
        "reference_bankfeed": "00000084",
        "object_status_id": "5a0f5f2b-0157-4853-8bda-35c947a56eb9",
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
        "customer_id": "b794c6df-ed38-4301-b4da-21560807bef6",
        "company_id": None,
        "date_init": "01/02/2024",
        "date_end": "05/03/2024",
        "reference_bankfeed": None,
    }


def update_customer_payment():
    return {
        "associate": 1,
        "payment_id": "ae5741ce-17ac-46c9-8744-270976568191",
        "customer_id": "f0e4aaea-d0e5-440a-a2fc-e6d161ffa76a",
        "cat_tax_id": "e69e6180-7a86-4d5b-b1af-1c05291e2c47",
        "financial_expense": 10,
    }


def generate_uuid():
    return uuid7()

def generate_invoice_classification():
    return {
            "cat_invoice_type_id" : "513aa2ca-f78f-440e-9d3b-eba3b152480b",
            "cat_invoice_subcategory_id"  : "ea58165a-4ca1-4deb-9150-2e08df930573",
            "cat_invoice_operation_class_id":"bf1b5425-aa15-422c-b389-bb8b2f3c9d2a",
            "cat_payment_invoice_id": "777cf836-5b8a-4559-85e4-615c32a6d6cd"
    }

def generate_invoice_general_public(invoice_id):
    invoice_general_public_id = generate_uuid()
    return {
        "general_public_id": invoice_general_public_id,
        "document_id": invoice_id,
        "cat_meses_sat_id": "ddcdf3b5-0bfb-4473-b05a-69773ccb5b29",
        "meses_value": "08",
        "cat_periodicidad_sat_id": "2155a950-5811-41a8-bb51-09227ee89911",
        "perioricidad_value": "SEMANAL",
        "year": 2029,
    }


def generate_invoice_detail():
    return {
        "objeto_impuesto": "01",
        "description": "DESCRIPCIÓN DUMMY",
        "cuenta_predial_numero": "2312",
        "quantity": "1",
        "unit_price": "232.12",
        "cat_claveunidad_sat_id": "f0946a9a-4b31-49bc-833e-52f9128a3a52",
        "clave_unidad_value": "H87",
        "cat_producto_servicio_id": "cc215165-0e2c-4866-ba75-d0ff7f5a2a10",
        "producto_servicio_value": "86111602",
        "producto_servicio_descripcion_value": "SERVICIO",
        "discount": "0.0",
        "invoice_cuenta_terceros" : {
            "rfc" :"tohm980830t15",
            "name": "MISAEL J TOVAR TERCERO",
            "cp" : "2343",
            "address" : "av iman 30",
            "cat_regimenfiscal_sat_id" : "a65b6712-8f85-4a5d-bfa3-f73401cf5d76"
        }
    }


def generate_invoice_fixed_data(invoice_id):
    invoice_fixed_data_id = generate_uuid()
    return {
        "invoice_fixed_data_id": invoice_fixed_data_id,
        "invoice_id": invoice_id,
        "customer_id": "28943744-3d05-472d-a728-86fc580eb281",
        "customer_name_id": "52c9d8ca-ae06-4d09-9ecd-204d3c983948",
        "customer_address_id": "b1477afe-87c2-45f4-8e09-6ce593199db3",
        "cat_usocfdi_sat_id": "07448d22-6ab9-45f1-a56a-c63e8508199c",
        "usocfdi_sat": "G01",
        "cat_regimenfiscal_sat_id": "03ab1da6-92bf-43c9-8ba4-50e61bd22bd1",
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
        "cat_moneda_sat_id": "55bc3ff3-984c-4274-861d-da2757ab62ac",
        "moneda_value": "MXN",
        "IVA": "16.00",
        "tax_number": "9IDKW9S-234ASC-234ACD-456-98765432",
        "tax_value": "0.16",
        "discount": "0.0",
        "cat_formapago_sat_id": "8a9720c6-d6a9-4739-a832-1e27ddc48e6e",
        "forma_pago_value": "03",
        "cat_metodopago_sat_id": "b2f871b3-1026-41c9-ab39-a7e9445ffa07",
        "metodo_pago_value": "PUE",
        "iva_cat_taxes_id": "66bdf1d6-736e-4877-8375-e9cd06b97825",
        "ieps_cat_taxes_id": "72824437-ba53-44fe-ab06-f37ee4023b04",
        "withheld_iva_cat_taxes_id": "08bf2186-7299-4eba-b43b-9a58303a289e",
        "company_id": "03ab1da6-92bf-43c9-8ba4-50e61bd22bd1",
        "subsidiary_id": "03ab1da6-92bf-43c9-8ba4-50e61bd22bd1",
        "product_id": "03ab1da6-92bf-43c9-8ba4-50e61bd22bd1",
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
        generate_invoice_detail()]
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
        "total_related": 157.76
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
    credit_note["credit_note_fixed_data"] = generate_credit_note_fixed_data(credit_note_id)
    credit_note["credit_note_details"] = [generate_credit_note_detail(credit_note_id), generate_credit_note_detail(credit_note_id)]
    credit_note["credit_note_invoices"] = [generate_credit_note_invoice(credit_note_id), generate_credit_note_invoice(credit_note_id)]

    return credit_note
