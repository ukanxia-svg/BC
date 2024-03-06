from uuid_extensions import uuid7
from faker import Faker
from datetime import datetime
from ds_protobus.protos.common import communication_pb2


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
