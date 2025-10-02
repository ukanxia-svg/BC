from dataclasses import asdict
from decimal import Decimal

from domain.aggregates.invoice_aggregate import InvoiceAggregate
from domain.entities2.Invoices.XmlEntity import AddendaValue, Header, GeneralPublicData, RelatedCFDI, Traslado
from domain.entities2.strategies.taxes.ImporteTrasladadoStrategy import ImporteTrasladadoStrategy
from domain.utils.replace_to_str import replace_none
from domain.utils.status_enums import Taxes


def map_to_header_xml(aggregate: InvoiceAggregate) -> Header:
    is_exento = aggregate.invoice.iva_cat_taxes_id == Taxes.EXENTO.value
    strategy_importe_trasladado = ImporteTrasladadoStrategy()
    importe_trasladado = strategy_importe_trasladado.calculate(aggregate.invoice)
    
    traslado_header_set = Traslado(
            tasa_cuota=str(aggregate.data.get('tax_number')),
            base=str(importe_trasladado),
            importe=aggregate.invoice.iva_amount,
            factor= "Exento" if is_exento else "Tasa",
            impuesto="002",
            codigo_multiple="TrasladoConcepto",
        )
            
    header = Header(
        iva= "" if is_exento else aggregate.invoice.iva_amount,
        subtotal=aggregate.invoice.subtotal,
        total=aggregate.invoice.total,
        tipo_cambio="1" if aggregate.data.get("moneda_value", "") == "MXN" else aggregate.invoice.exchange_rate,
        moneda=aggregate.data.get("moneda_value"),
        observaciones=aggregate.invoice.observations,
        sociedad="",
        ivapct="" if is_exento else aggregate.data.get("tax_value"),
        descuento=aggregate.invoice.discount,
        forma_pago=aggregate.data.get("forma_pago_value", "99"),
        metodo_pago=aggregate.data.get("metodo_pago_value", ""),
        id_direccion_emision=aggregate.data.get("sender_address_id", ""),
        regimen_fiscal_emisor=aggregate.data.get("regimen_fiscal_emisor_value", ""),
        lugar_expedicion=aggregate.data.get("zip_code_company", ""),
        num_cta_pago="",
        ri=aggregate.data.get("ri", ""),
        residencia_fiscal=replace_none(aggregate.fixed_data.country_sat_key, aggregate.fixed_data.country),
        total_retenidos=aggregate.invoice.iva_amount_withheld,
        incluir_domicilio_pdf="1" if aggregate.data.get("show_address_pdf") else "0",
        fixed_data={},
        retencion=[],
        traslado=[],
        related_cfdi=[],
        data_general_data={},
        num_reg_id_trib=aggregate.invoice.identificacion_trib,
        manual_send=aggregate.data.get("manual_send", False),
        condicion_pago=aggregate.invoice.payment_condition,
        serie=aggregate.data.get("serie_value", ""),
        format_stamp=aggregate.data.get("format_stamp", False) if aggregate.data.get("format_stamp") else False,
        request_input_id=aggregate.data.get("request_input_id", "") if aggregate.data.get("request_input_id") else "",
    )
    header.traslado.append(traslado_header_set)
    
    # Map addenda header
    if len(aggregate.addendas_headers) > 0:
        for addenda_head in aggregate.addendas_headers:
                addenda_to_head = AddendaValue(
                    key=str(addenda_head.pac_name),
                    value=str(addenda_head.addenda_control_value or ""),
                )
                header.addenda_header.append(addenda_to_head)
    
    # CFDI RELATIONSHIP
    if len(aggregate.data.get("related_cfdis", [])) > 0:
            for relationship in aggregate.data.get("related_cfdis", []):
                relations = RelatedCFDI(
                    relation_type=str( relationship.get("clave_tipo_relacion_sat")),
                    uuid_postmark=str(relationship.get("uuid_postmark_related")),
                )
                header.related_cfdi.append(relations)
                
    # retencion
    if Decimal(aggregate.invoice.iva_amount_withheld):
        retencion_header_set = Traslado(
                    tasa_cuota="",
                    base="",
                    factor="",
                    importe=aggregate.invoice.iva_amount_withheld,
                    impuesto="002",
                    codigo_multiple="cfdiImpuestos",
                )
        header.retencion.append(retencion_header_set)
    
    return header
