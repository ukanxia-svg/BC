from decimal import Decimal
from typing import List

from domain.aggregates.InvoiceAggregate import InvoiceAggregate
from domain.entities2.Invoices.XmlEntity import AddendaValue, Body, CuentaTerceros, Traslado
from domain.utils.status_enums import Taxes


def map_to_body_xml(aggregate: InvoiceAggregate) -> List[Body]:
    """
    Mapea cada detalle de la factura a un mensaje Body. Devuelve siempre
    una lista (aunque sea de un solo elemento), para que en el .proto se
    satisfaga el repeated Body body.
    """
    bodies: List[Body] = []
    is_exento = aggregate.invoice.iva_cat_taxes_id == Taxes.EXENTO.value

    # Recorremos cada detalle para crear su propio Body
    for idx, detail in enumerate(aggregate.details, start=1):
        # -- 1) Construir la lista de Traslado para este detalle --
        trasladado_body = []

        # a) Si tiene IEPS > 0, agregamos un Traslado de tipo IEPS
        if Decimal(detail.ieps_amount) > 0:
            traslado_ieps_body = Traslado(
                tasa_cuota=str(detail.fee_ieps),
                base=str(detail.taxable_base),
                importe=str(detail.ieps_amount),
                factor="Tasa",
                impuesto="003",
                codigo_multiple="TrasladoConcepto",
            )
            trasladado_body.append(traslado_ieps_body)

        # b) Siempre (IVA), incluso si es exento ponemos campos vacíos donde corresponda
        traslado_IVA_body = Traslado(
            tasa_cuota="" if is_exento else str(aggregate.data.get("tax_number")),
            base=str(Decimal(detail.taxable_base) + Decimal(detail.ieps_amount)),
            importe="" if is_exento else str(detail.iva_amount),
            factor="Exento" if is_exento else "Tasa",
            impuesto="002",
            codigo_multiple="TrasladoConcepto",
        )
        trasladado_body.append(traslado_IVA_body)

        # -- 2) Construir el Body para este detail --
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
            traslado=trasladado_body,  # Ya es lista de Traslado
            renglon=str(idx),
            retencion=[],      # Lo llenamos más abajo si corresponde
            addenda_body=[],   # Lo llenamos más abajo si hay addendas
        )

        # -- 3) Si hay addendas en aggregate, agregarlas a Body.addenda_body --
        if len(aggregate.addendas_details) > 0:
            for addenda_detail in aggregate.addendas_details:
                addenda_to_body = AddendaValue(
                    key=str(addenda_detail.pac_name),
                    value=str(addenda_detail.addenda_control_value),
                )
                body.addenda_body.append(addenda_to_body)

        # -- 4) Si detail tiene cuenta_terceros, asignarla como mensaje CuentaTerceros --
        if detail.invoice_cuenta_terceros:
            body.cuenta_terceros = CuentaTerceros(
                rfc=str(detail.invoice_cuenta_terceros.rfc or ""),
                name=str(detail.invoice_cuenta_terceros.name or ""),
                address=str(detail.invoice_cuenta_terceros.cp or ""),
                regimen_fiscal=str(detail.invoice_cuenta_terceros.regimenfiscal_sat or ""),
            )

        # -- 5) Si hay IVA retenido > 0, construir un Traslado de retención (tipo “RetencionConcepto”) --
        if Decimal(detail.iva_amount_withheld) > 0:
            traslado_iva_ret = Traslado(
                tasa_cuota=str(detail.fee_iva_withheld),
                base=str(detail.taxable_base),
                importe=str(detail.iva_amount_withheld),   # Convertir siempre a str
                factor="Tasa",
                impuesto="002",
                codigo_multiple="RetencionConcepto",
            )
            body.retencion.append(traslado_iva_ret)

        # Finalmente agregamos este Body a la lista
        bodies.append(body)

    return bodies
