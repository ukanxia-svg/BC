from decimal import Decimal
from typing import List

from domain.aggregates.invoice_aggregate import InvoiceAggregate
from domain.entities2.Invoices.XmlEntity import AddendaValue, Body, CuentaTerceros, Traslado
from domain.utils.status_enums import Taxes


def map_to_body_xml(aggregate: InvoiceAggregate) -> List[Body]:
    """Mapea un agregado de factura a una lista de Body XML."""
    bodies: List[Body] = []
    is_exento = aggregate.invoice.iva_cat_taxes_id == Taxes.EXENTO.value

    for idx, detail in enumerate(aggregate.details, start=1):
        body = _create_body_from_detail(detail, aggregate, is_exento, idx)
        bodies.append(body)

    return bodies


def _create_body_from_detail(detail, aggregate: InvoiceAggregate, is_exento: bool, idx: int) -> Body:
    """Crea un objeto Body desde un detalle específico."""
    trasladado_body = _build_traslado_body(detail, aggregate, is_exento)
    
    body = Body(
        objeto_impuesto=str(detail.objeto_impuesto),
        comentario=str(detail.description),
        cantidad=str(detail.quantity),
        concepto=str(detail.description),
        importe=str(detail.subtotal),
        cuenta_predial=str(detail.cuenta_predial_numero or ""),
        descripcion=str(detail.description),
        precio_unitario=str(detail.unit_price),
        unidad_medida_m_u=str(detail.unidad_medida_m_u or ""),
        producto_servicio=str(detail.producto_servicio_value or ""),
        descuento=str(detail.discount),
        unidad_medida=str(detail.clave_unidad_value or ""),
        traslado=trasladado_body,
        renglon=str(idx),
        retencion=[],
        addenda_body=[],
    )

    _add_addenda_to_body(body, aggregate.addendas_details)
    _add_cuenta_terceros_to_body(body, detail)
    _add_retencion_to_body(body, detail)

    return body


def _build_traslado_body(detail, aggregate: InvoiceAggregate, is_exento: bool) -> List[Traslado]:
    """Construye la lista de traslados para un detalle."""
    trasladado_body = []
    
    # Agregar IEPS si aplica
    if Decimal(detail.ieps_amount) > 0:
        ieps_traslado = _create_ieps_traslado(detail)
        trasladado_body.append(ieps_traslado)
    
    # Agregar IVA
    iva_traslado = _create_iva_traslado(detail, aggregate, is_exento)
    trasladado_body.append(iva_traslado)
    
    return trasladado_body


def _create_ieps_traslado(detail) -> Traslado:
    """Crea el traslado de IEPS."""
    return Traslado(
        tasa_cuota=str(detail.fee_ieps),
        base=str(detail.taxable_base),
        importe=str(detail.ieps_amount),
        factor="Tasa",
        impuesto="003",
        codigo_multiple="TrasladoConcepto",
    )


def _create_iva_traslado(detail, aggregate: InvoiceAggregate, is_exento: bool) -> Traslado:
    """Crea el traslado de IVA."""
    return Traslado(
        tasa_cuota="" if is_exento else str(aggregate.data.get("tax_number")),
        base=str(Decimal(detail.taxable_base) + Decimal(detail.ieps_amount)),
        importe="" if is_exento else str(detail.iva_amount),
        factor="Exento" if is_exento else "Tasa",
        impuesto="002",
        codigo_multiple="TrasladoConcepto",
    )


def _add_addenda_to_body(body: Body, addendas_details: List) -> None:
    """Agrega addenda al body si existen detalles de addenda."""
    if not addendas_details:
        return
        
    for addenda_detail in addendas_details:
        addenda_to_body = AddendaValue(
            key=str(addenda_detail.pac_name),
            value=str(addenda_detail.addenda_control_value),
        )
        body.addenda_body.append(addenda_to_body)


def _add_cuenta_terceros_to_body(body: Body, detail) -> None:
    """Agrega cuenta de terceros al body si existe."""
    if not detail.invoice_cuenta_terceros:
        return
        
    body.cuenta_terceros = CuentaTerceros(
        rfc=str(detail.invoice_cuenta_terceros.rfc or ""),
        name=str(detail.invoice_cuenta_terceros.name or ""),
        address=str(detail.invoice_cuenta_terceros.cp or ""),
        regimen_fiscal=str(detail.invoice_cuenta_terceros.regimenfiscal_sat or ""),
    )


def _add_retencion_to_body(body: Body, detail) -> None:
    """Agrega retención al body si aplica."""
    if Decimal(detail.iva_amount_withheld) <= 0:
        return
        
    traslado_iva_ret = Traslado(
        tasa_cuota=str(detail.fee_iva_withheld),
        base=str(detail.taxable_base),
        importe=str(detail.iva_amount_withheld),
        factor="Tasa",
        impuesto="002",
        codigo_multiple="RetencionConcepto",
    )
    body.retencion.append(traslado_iva_ret)