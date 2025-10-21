from typing import Dict, List

def build_payment_record_pending_proof_retention_notification_html(params: Dict[str, str]) -> str:
    payment_records_html = ""
    payment_records = params.get('payment_records', [])
    
    for record in payment_records:
        payment_records_html += f"""
                            <div class="table-container">
                                <table>
                                    <tbody>
                                        <tr><td class="label">Cliente:</td><td class="value">{record.get('name', '')}</td></tr>
                                        <tr><td class="label">Folios:</td><td class="value">{record.get('folios', '')}</td></tr>
                                        <tr><td class="label">Cuenta:</td><td class="value">{record.get('bank_account', '')}</td></tr>
                                        <tr><td class="label">Referencia:</td><td class="value">{record.get('reference_bankfeed', '')}</td></tr>
                                        <tr><td class="label">Monto Total:</td><td class="value">{record.get('total_amount', '0.00')}</td></tr>
                                        <tr><td class="label">Fecha de creación:</td><td class="value">{record.get('created_at', '')}</td></tr>
                                    </tbody>
                                </table>
                            </div>
                            <hr>"""

    return f"""
        <!DOCTYPE html>
        <html lang="es">
            <head>
                <meta charset="UTF-8">
                <link href="https://fonts.googleapis.com/css2?family=Poppins:wght@300;400;600&display=swap" rel="stylesheet">
                <style>
                    body {{
                        font-family: 'Poppins', sans-serif;
                        margin: 0;
                        padding: 0;
                        background-color: #f9f9f9;
                        color: #333;
                    }}
                    .container {{
                        max-width: 900px;
                        margin: 30px auto;
                        background-color: #ffffff;
                        border-radius: 8px;
                        box-shadow: 0 2px 8px rgba(0,0,0,0.1);
                        overflow: hidden;
                    }}
                    .header {{
                        background-color: #86D3FF;
                        color: #000;
                        padding: 20px;
                        text-align: center;
                        font-size: 20px;
                        font-weight: bold;
                    }}
                    .table-container {{
                        padding: 20px;
                        text-align: left;
                    }}
                    table {{
                        text-align: left;
                        border-collapse: collapse;
                        min-width: 600px;
                        width: 100%;
                    }}
                    td {{
                        padding: 6px 12px;
                        vertical-align: top;
                    }}
                    td.label {{
                        font-weight: bold;
                        text-align: right;
                        white-space: nowrap;
                        width: 180px; 
                    }}
                    td.value {{
                        text-align: left;
                    }}
                    .footer {{
                        font-size: 12px;
                        color: #888;
                        text-align: center;
                        padding: 15px;
                        background-color: #f1f1f1;
                    }}
                    hr {{
                        border: 0;
                        border-top: 1px solid #e0e0e0;
                        margin: 20px 0;
                    }}
                    p {{
                        padding: 16px;
                        margin: 10px 0;
                        line-height: 1.6;
                    }}
                    .summary {{
                        background-color: #fff3cd;
                        border: 1px solid #ffeaa7;
                        border-radius: 4px;
                        padding: 15px;
                        margin: 20px;
                        color: #856404;
                    }}
                </style>
            </head>
            <body>
                <div class="container">
                    <div class="header">{params.get('title', 'Registros de Pago Pendientes')}</div>

                    <p>Hola, <strong>{params.get('user', 'Usuario')}</strong>.</p>
                    
                    <div class="summary">
                        <p><strong>Existen {params.get('payment_records_count', '0')} registros pendientes de Constancia de Retención por un total de {params.get('payment_records_total_amount', '0.00')}.</strong></p>
                        <p>A continuación se muestran los detalles de cada registro:</p>
                    </div>

                    {payment_records_html}

                    <div class="footer">
                        Este correo es generado automáticamente. Por favor, no responda a este mensaje.
                    </div>
                </div>
            </body>
        </html>
    """

class PendingProofRetentionNotificationParams:
    def __init__(
        self,
        title: str,
        user: str,
        payment_records: List[Dict[str, str]]
    ):
        self.title = title
        self.user = user
        self.payment_records = payment_records
        self.payment_records_count = len(payment_records)

    def to_dict(self) -> Dict[str, any]:
        return {
            "title": self.title,
            "user": self.user,
            "payment_records": self.payment_records,
            "payment_records_count": str(self.payment_records_count)
        }
