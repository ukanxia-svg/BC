from decimal import Decimal
from domain.entities2.Invoices.XmlEntity import AddendaValue, Header, ImpuestoRetencionLocal, RelatedCFDI, Traslado

from domain.aggregates.invoice_aggregate import InvoiceAggregate
from domain.entities2.Invoices.XmlEntity import AddendaValue, Header, GeneralPublicData, RelatedCFDI, Traslado
from domain.entities2.strategies.taxes.ImporteTrasladadoStrategy import ImporteTrasladadoStrategy
from domain.utils.replace_to_str import replace_none
from domain.utils.status_enums import Taxes


def map_to_header_xml(aggregate: InvoiceAggregate) -> Header:
    is_exento = aggregate.invoice.iva_cat_taxes_id == Taxes.EXENTO.value
    strategy_importe_trasladado = ImporteTrasladadoStrategy()
    importe_trasladado = strategy_importe_trasladado.calculate(aggregate.invoice)
            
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
    # Trasladados
    traslados_header = _build_traslado_header(aggregate, is_exento, importe_trasladado)
    header.traslado.extend(traslados_header)
    create_impuesto_retencion_local(aggregate, header)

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

def _build_traslado_header(aggregate: InvoiceAggregate, is_exento: bool, importe_trasladado: str) -> list[Traslado]:
    """Construye la lista de traslados para el header."""
    traslados = []
    
    # Agregar IEPS si aplica
    ieps_traslados = _create_ieps_traslado_header(aggregate)
    traslados.extend(ieps_traslados)

    # Agregar IVA
    iva_traslado = _create_iva_traslado_header(aggregate, is_exento, importe_trasladado)
    traslados.append(iva_traslado)
    
    return traslados


def _create_ieps_traslado_header(aggregate: InvoiceAggregate) -> list[Traslado]:
    """Crea los traslados de IEPS para el header."""
    ieps_traslados = []
    
    ieps_by_fee = {}
    
    for detail in aggregate.details:
        if Decimal(detail.ieps_amount or "0") > 0:
            fee_key = str(detail.fee_ieps)
            if fee_key not in ieps_by_fee:
                ieps_by_fee[fee_key] = Decimal("0")
            ieps_by_fee[fee_key] += Decimal(detail.ieps_amount)
    
    if ieps_by_fee:
        for fee_ieps, fee_amount in ieps_by_fee.items():
            ieps_traslado = Traslado(
                tasa_cuota=fee_ieps,
                base=str(aggregate.invoice.subtotal),
                importe=str(fee_amount.quantize(Decimal("0.01"))),
                factor="Tasa",
                impuesto="003",
                codigo_multiple="cfdiImpuestos",
            )
            ieps_traslados.append(ieps_traslado)
    
    return ieps_traslados


def _create_iva_traslado_header(aggregate: InvoiceAggregate, is_exento: bool, importe_trasladado: str) -> Traslado:
    """Crea el traslado de IVA para el header."""
    return Traslado(
        tasa_cuota=str(aggregate.data.get('tax_number')),
        base=str(importe_trasladado),
        importe=aggregate.invoice.iva_amount,
        factor="Exento" if is_exento else "Tasa",
        impuesto="002",
        codigo_multiple="cfdiImpuestos",
    )

def create_impuesto_retencion_local(aggregate: InvoiceAggregate, header: Header) -> None:
    if Decimal(aggregate.invoice.amount_retained or "0") > 0:
        retained_fee = Decimal(aggregate.invoice.retained_fee or "0")
        
        if aggregate.invoice.type_retained and aggregate.invoice.type_retained.upper() == "MILLAR":
            imp_loc_retenido = f"RETENCIÓN DEL {retained_fee} AL MILLAR"
            tasa_retencion = str((retained_fee / Decimal("10")).quantize(Decimal("0.1")))
        else:
            imp_loc_retenido = f"Derecho de {retained_fee:.1f}%"
            tasa_retencion = str((retained_fee / Decimal("10")).quantize(Decimal("0.1")))
        
        header.retencion_local = ImpuestoRetencionLocal(
            codigo_multiple="RetencionesLocales",
            importe=str(aggregate.invoice.amount_retained),
            imp_loc_retenido=imp_loc_retenido,
            tasa_retencion=tasa_retencion,
        )
