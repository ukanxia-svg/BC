from typing import List, Optional
from sqlmodel import Field, SQLModel


class DataGeneralCreditNotes(SQLModel):
    meses: Optional[str] = Field(default=None)
    perioricidad: Optional[str] = Field(default=None)
    year: Optional[str] = Field(default=None)


# Message: FixedData
class FixedData(SQLModel):
    estado: Optional[str] = Field(default=None)
    colonia: Optional[str] = Field(default=None)
    codigo_postal: Optional[str] = Field(default=None)
    calle: Optional[str] = Field(default=None)
    localidad: Optional[str] = Field(default=None)
    municipio: Optional[str] = Field(default=None)
    numero_interior: Optional[str] = Field(default=None)
    numero_exterior: Optional[str] = Field(default=None)
    pais: Optional[str] = Field(default=None)
    regimen_fiscal: Optional[str] = Field(default=None)
    usocfdi_sat: Optional[str] = Field(default=None)
    name: Optional[str] = Field(default=None)
    rfc: Optional[str] = Field(default=None)
    short_name: Optional[str] = Field(default=None)
    email: Optional[str] = Field(default=None)
    id_exterior: Optional[str] = Field(default=None)


class TrasladoCreditNote(SQLModel):
    tasa_cuota: Optional[str] = Field(default=None)
    importe: Optional[str] = Field(default=None)
    base: Optional[str] = Field(default=None)
    impuesto: Optional[str] = Field(default=None)
    cfdi_impuesto: Optional[str] = Field(default=None)
    factor: Optional[str] = Field(default=None)
    codigo_multiple: Optional[str] = Field(default=None)


class RetencionCreditNote(SQLModel):
    tasa_cuota: Optional[str] = Field(default=None)
    importe: Optional[str] = Field(default=None)
    base: Optional[str] = Field(default=None)
    impuesto: Optional[str] = Field(default=None)
    cfdi_impuesto: Optional[str] = Field(default=None)
    factor: Optional[str] = Field(default=None)
    codigo_multiple: Optional[str] = Field(default=None)


class CfdiRelacionado(SQLModel):
    uuid_postmark: Optional[str] = Field(default=None)
    relation_type: Optional[str] = Field(default=None)


class HeaderCreditNote(SQLModel):
    total: Optional[str] = Field(default=None)
    tipo_documento: Optional[str] = Field(default=None)
    tipo_cambio: Optional[str] = Field(default=None)
    subtotal: Optional[str] = Field(default=None)
    observaciones: Optional[str] = Field(default=None)
    moneda: Optional[str] = Field(default=None)
    procesoId: Optional[str] = Field(default=None)
    iva: Optional[str] = Field(default=None)
    sociedad: Optional[str] = Field(default=None)
    ivapct: Optional[str] = Field(default=None)
    forma_pago: Optional[str] = Field(default=None)
    metodo_pago: Optional[str] = Field(default=None)
    id_direccion_emision: Optional[str] = Field(default=None)
    regimen_fiscal_emisor: Optional[str] = Field(default=None)
    lugar_expedicion: Optional[str] = Field(default=None)
    num_cta_pago: Optional[str] = Field(default=None)
    ri: Optional[str] = Field(default=None)
    residencia_fiscal: Optional[str] = Field(default=None)
    id_externo: Optional[str] = Field(default=None)
    total_traslados: Optional[str] = Field(default=None)
    total_retenidos: Optional[str] = Field(default=None)
    incluir_domicilio_pdf: Optional[str] = Field(default=None)
    data_general_data: Optional[DataGeneralCreditNotes] = None
    fixed_data: Optional[FixedData]
    translado: Optional[List[TrasladoCreditNote]] = Field(None, alias="traslado")
    retencion: Optional[List[RetencionCreditNote]] = Field(None, alias="retencion")
    related_cfdi: Optional[List[CfdiRelacionado]] = Field(None, alias="related_cfdi")


class RetencionConcept(SQLModel):
    tasa_cuota: Optional[str] = Field(default=None)
    importe: Optional[str] = Field(default=None)
    base: Optional[str] = Field(default=None)
    impuesto: Optional[str] = Field(default=None)
    factor: Optional[str] = Field(default=None)
    codigo_multiple: Optional[str] = Field(default=None)


class TrasladoConcept(SQLModel):
    tasa_cuota: Optional[str] = Field(default=None)
    importe: Optional[str] = Field(default=None)
    base: Optional[str] = Field(default=None)
    impuesto: Optional[str] = Field(default=None)
    factor: Optional[str] = Field(default=None)
    codigo_multiple: Optional[str] = Field(default=None)


class BodyCreditNote(SQLModel):
    objeto_impuesto: Optional[str] = Field(default=None)
    comentario: Optional[str] = Field(default=None)
    cuenta_predial: Optional[str] = Field(default=None)
    cantidad: Optional[str] = Field(default=None)
    concepto: Optional[str] = Field(default=None)
    importe: Optional[str] = Field(default=None)
    precio_unitario: Optional[str] = Field(default=None)
    unidad_medida_m_u: Optional[str] = Field(default=None)
    producto_servicio: Optional[str] = Field(default=None)
    unidad_medida: Optional[str] = Field(default=None)
    descripcion: Optional[str] = Field(default=None)
    renglon: Optional[str] = Field(default=None)
    traslado: Optional[List[RetencionConcept]] = Field(None, alias="traslado")
    retencion: Optional[List[TrasladoConcept]] = Field(None, alias="retencion")


class ElectronicPostmarkSendCreditNote(SQLModel):
    electronic_postmark_id: str = Field(None, alias="electronic_postmark_id")
    cfdi_id: str = Field(None, alias="cfdi_id")
    tracking_folio: str = Field(None, alias="tracking_folio")


class XmlSetCreditNote(SQLModel):
    electronic_postmark: Optional[ElectronicPostmarkSendCreditNote] = Field(
        None, alias="electronic_postmark"
    )
    header: HeaderCreditNote
    body: Optional[List[BodyCreditNote]] = Field(None, alias="body")
