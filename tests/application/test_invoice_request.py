from result import Ok, Err
from tests.fixtures.common import context_create, invoice_create
import uuid
from uuid_extensions import uuid7
# Importa tu función principal
from application.actions.invoice.invoice_request import invoice_request_create, get_invoices_services
from application.actions.invoice.invoice_batch_build import invoices_batch_create_build
from src.application.actions.invoice.invoices_batch import invoices_batch_front

# Datos de prueba

test_data = {
    "invoice_request": [
        {
            "subsidiary": "019055d0-7a3c-7972-87f3-b52706b4fc67",
            "date_request": "2025-06-10",
            "process_type": "NORMAL",
            "invoice": [
                {
                    "customer": [{
                        "rfc": "TEL721214GK7",
                        "zip": "01210",
                        "customer_name": "TELEVISA",
                        "street": "VASCO DE QUIROGA",
                        "indoor_number": "",
                        "outdoor_number": "2000",
                        "country": "MEXICO",
                        "estate": "CIUDAD DE MEXICO",
                        "city": "CIUDAD DE MEXICO",
                        "neigborhood": "SANTA FE"
                    }],
                    "iva_tax_number": "0.16",
                    "cost_center": "2497",
                    "currency": "MXN",
                    "formapago": "30",
                    "ri": "500",
                    "contract": "",
                    "exchange_rate": "1",
                    "payment_invoice": "E",
                    "invoice_type": "GB",
                    "invoice_subcat": "GI",
                    "operation_class": "SEAM",
                    "requesting_user": "1120400",
                    "usocfdi": "G01",
                    "metodopago": "PUE",
                    "subtotal": "50",
                    "total": "100",
                    "discount": "0",
                    "gp_year": "2025",
                    "gp_periodicidad_sat": "01",
                    "gp_meses_sat": "01",
                    "business_area": "TVP",
                    "serie": "AZ",
                    "serial_number": "SN123",
                    "invoicedetail": [
                        {
                            "quantity": "2",
                            "unit_price": "1500",
                            "discount": "100",
                            "producto": "31191500",
                            "medida": "ACT",
                            "concept": "Servicio mensual",
                            "cost_center": "2497",
                            "ieps_tax_number": "0",
                            "cuenta_predial_numero": "5",
                            "ct_rfc": "",
                            "ct_name": "",
                            "ct_regimenfiscal": "",
                            "ct_cp": ""
                        }
                    ],
                    "related_cfdis": [
                        #{
                            #"tiporelacion_sat": "",
                            #"related_invoice":"" #"5557704d-654e-45f5-9af9-a975c02379ff"
                        #}
                    ]
                }
            ]
        }
    ]
}

test_batch_recibed = {
    'data': [
        {
            'ID': 'PRODOP', 
            'RFC': 'EPR-150122-BWA', 
            'OBSERVACIONES': 'REEMB DE GASTOS 0605 a 0608 Diciembre 2024', 
            'TASA_IVA': '0.16', 
            'CC': '2497', 
            'MONEDA': 'MXN', 
            'FORMA': '99', 
            'RI': '0503340', 
            'AREA': 'GCTER', 
            'TIPOCAMBIO': '1', 
            'TIPOINGRESO': 'FIL', 
            'TIPOFACT': 'NO', 
            'SUBTIPOFACT': 'SPI', 
            'CLASEOPERACION': 'GAFS', 
            'SOLICITAFACT': '1120400', 
            'USO': 'G03', 
            'MPAGO': 'PPD', 
            'SERIE': 'AP', 
            'FILENAME': 'Batch Facturación CFDI 4.00 ExentoYOtros.xlsx', 
            'BatchInvoiceDetailData': [
                {
                    'CANTIDAD': '1', 
                    'PRECIOUNITARIO': '1034351.2', 
                    'DESCUENTO': '0', 
                    'PRODUCTO': '01010101', 
                    'MEDIDA': 'E48', 
                    'CONCEPTO': 'REEMB DE GASTOS 0605 a 0608 Diciembre 2024'
                }
            ]
        }
    ]
}

test_general_public = {
    'data': [
        {
            'ID': 'PUEN17',
            "invoice_batch_id" : "01976ae4-763d-71da-960d-ab3298803269",
            'RFC': 'XAXX-010101-000',
            'OBSERVACIONES': 'BOLETO GENERAL MEXICO OPEN 2025, ABONO FIN DE SEMANA 3 DÍAS, VIERNES A DOMINGO. BOLETOS 63  PRECIO UNITARIO 4,000.00 SUBTOTAL 252,000.00 DESCUENTO 63,000.00',
            'TASA_IVA': '0',
            'CC': '900826',
            'MONEDA': 'MXN',
            'FORMA': '03',
            'RI': '0503333',
            'AREA': 'TWO',
            'TIPOCAMBIO': '1',
            'TIPOINGRESO': 'OI',
            'TIPOFACT': 'NC',
            'SUBTIPOFACT': 'VBODTE',
            'SOLICITAFACT': 'JCHERNANDEZ',
            'USO': 'G03',
            'MPAGO': 'PUE',
            'SERIALNUMBER': 'ZPPGA',
            'SERIE': 'ZPPGA',
            'IO_YEAR': '2024',
            'IO_PERIODICIDAD': '04',
            'IO_MONTH': '12',
            'FILENAME': '001 - BACH Publico general.xlsx',
            'BatchInvoiceDetailData': [
                {
                    'CANTIDAD': '1',
                    "invoice_batch_detail_id" : "01976ae5-8edd-7b77-a0d1-1f17c72be3cb",
                    'PRECIOUNITARIO': '189000',
                    'DESCUENTO': '0',
                    'PRODUCTO': '01010101',
                    'MEDIDA': 'E48',
                    'CONCEPTO': 'BOLETO GENERAL MEXICO OPEN 2025, ABONO FIN DE SEMANA 3 DÍAS, VIERNES A DOMINGO. BOLETOS 63  PRECIO UNITARIO 4,000.00 SUBTOTAL 252,000.00 DESCUENTO 63,000.00',
                    'TASA_IEPS': '0.304'
                }
            ]
        }
    ]
}

test_relation = {
    'data' : [
        {
            'ID': 'DIGLLC',
            'RFC': 'XEXX010101000',
            'OBSERVACIONES': 'REEMB DE GASTOS 0500 a 0608 Diciembre 2024',
            'TASA_IVA': '0.16',
            'CC': '2497',
            'MONEDA': 'MXN',
            'FORMA': '99',
            'RI': '0500',
            'AREA': 'GCTER',
            'TIPOCAMBIO': '1',
            'TIPOINGRESO': 'FIL',
            'TIPOFACT': 'NO',
            'SUBTIPOFACT': 'SPI',
            'CLASEOPERACION': 'GAFS',
            'SOLICITAFACT': '1120400',
            'USO': 'G03',
            'MPAGO': 'PPD',
            'SERIE': 'AZ',
            'UUID': '5557704d-654e-45f5-9af9-a975c02379ff',
            'TIPORELACION': '04',
            'FILENAME': 'Batch - factura relacionada.xlsx',
            'BatchInvoiceDetailData' : [
                {
                    'CANTIDAD': '1',
                    'PRECIOUNITARIO': '3718',
                    'DESCUENTO': '0',
                    'PRODUCTO': '01010101',
                    'MEDIDA': 'E48',
                    'CONCEPTO': 'REEMB DE GASTOS 0500 a 0608 Diciembre 2024 01\nREEMB DE GASTOS 0500 a 0608 Diciembre 2024 02\nREEMB DE GASTOS 0500 a 0608 Diciembre 2024 3\nREEMB DE GASTOS 0500 a 0608 Diciembre 2024 4\nREEMB DE GASTOS 0500 a 0608 Diciembre 2024 5\nREEMB DE GASTOS 0500 a 0608 Diciembre 2024 6\nREEMB DE GASTOS 0500 a 0608 Diciembre 2024 7\nREEMB DE GASTOS 0500 a 0608 Diciembre 2024 8\nREEMB DE GASTOS 0500 a 0608 Diciembre 2024 9\nREEMB DE GASTOS 0500 a 0608 Diciembre 2024 10\nREEMB DE GASTOS 0500 a 0608 Diciembre 2024 11\nREEMB DE GASTOS 0500 a 0608 Diciembre 2024 12\nREEMB DE GASTOS 0500 a 0608 Diciembre 2024 13\nREEMB DE GASTOS 0500 a 0608 Diciembre 2024 14\nREEMB DE GASTOS 0500 a 0608 Diciembre 2024 15\nREEMB DE GASTOS 0500 a 0608 Diciembre 2024 16\nREEMB DE GASTOS 0500 a 0608 Diciembre 2024 17\nREEMB DE GASTOS 0500 a 0608 Diciembre 2024 18\nREEMB DE GASTOS 0500 a 0608 Diciembre 2024 20'
                }
            ]
        }
    ]
}


# Contexto simulado
test_context = {
    "request_id": uuid7(),
    "event": "billing-collect.invoice-request.create.in",
    "email": "test."
    "user@empresa.com",
    "session": None
}

test_service = {
    "process_type": "01"
}

# Ejecutar la función
#response = invoice_request_create(test_data, test_context)
#response = invoices_batch_front(test_general_public, test_context)
response = get_invoices_services(test_service, test_context)

# Mostrar el resultado
if isinstance(response, Ok):
    print("Resultado exitosoc Test:")
    import json
    print(json.dumps(response.value, indent=4))
elif isinstance(response, Err):
    print("Error Test:")
    print(response.ok_value if isinstance(response, Ok) else response.err_value)
