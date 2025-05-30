

from decimal import Decimal
from domain.aggregates.InvoiceAggregate import InvoiceAggregate
from domain.entities2.Invoices.XmlEntity import AddendaValue, Body, CuentaTerceros, Traslado
from domain.utils.status_enums import Taxes


def map_to_body_xml(aggregate: InvoiceAggregate) -> Body:
    renglon = 1
    trasladado_body = []
    is_exento = aggregate.invoice.iva_cat_taxes_id == Taxes.EXENTO.value
    
    for detail in aggregate.details:
        # Translados
        # IEPS
        if Decimal(detail.ieps_amount) > 0:
            
            traslado_ieps_body = Traslado(
                        tasa_cuota=str(detail.fee_ieps),
                        base=detail.taxable_base, 
                        importe=detail.ieps_amount,
                        factor="Tasa",
                        impuesto="003",
                        codigo_multiple="TrasladoConcepto",
                    )
            trasladado_body.append(traslado_ieps_body)
            
        traslado_IVA_body = Traslado(
                tasa_cuota= "" if is_exento else str(aggregate.data.get('tax_number')),
                base=str(detail.taxable_base + Decimal(detail.ieps_amount)),
                importe= "" if is_exento else (str(detail.iva_amount)),
                factor= "Exento" if is_exento else "Tasa",
                impuesto="002",
                codigo_multiple="TrasladoConcepto",
            )
        trasladado_body.append(traslado_IVA_body)
        
        body = Body(
            objeto_impuesto=detail.objeto_impuesto,
            comentario=detail.description,
            cantidad=detail.quantity,
            concepto=detail.description,
            importe=detail.subtotal,
            cuenta_predial=detail.cuenta_predial_numero,
            descripcion=detail.description,
            precio_unitario=detail.unit_price,
            unidad_medida_m_u=detail.unidad_medida_m_u,
            producto_servicio=detail.producto_servicio_value,
            descuento= detail.discount,
            unidad_medida=detail.clave_unidad_value,
            traslado=trasladado_body,
            renglon=renglon,
            retencion= [],
            addenda_body=[],
        )
        
        # Addenda body
        if len(aggregate.addendas_details) > 0:
            for addenda_detail in aggregate.addendas_details:
                addenda_to_body = AddendaValue(
                        key=str(addenda_detail.pac_name),
                        value=str(addenda_detail.addenda_control_value),
                    )
                body.addenda_body.append(addenda_to_body)
                
        if detail.invoice_cuenta_terceros:
            body.cuenta_terceros = CuentaTerceros(
                        rfc=detail.invoice_cuenta_terceros.rfc,
                        name=detail.invoice_cuenta_terceros.name,
                        address=detail.invoice_cuenta_terceros.cp,
                        regimen_fiscal= detail.invoice_cuenta_terceros.regimenfiscal_sat,
                    )
            
        # Retenciones
        # IVA WITHHELD
        
        if Decimal(detail.iva_amount_withheld) > 0:
            body.retencion.append(
                Traslado(
                    tasa_cuota=str(detail.fee_iva_withheld),
                    base=detail.taxable_base,
                    importe=detail.iva_amount_withheld,
                    factor="Tasa",
                    impuesto="002",
                    codigo_multiple="RetencionConcepto",
                )
            )
        renglon += 1
    
    return body