from typing import List, Optional
from pydantic import BaseModel
from sqlmodel import Field


class Traslado(BaseModel):
    tasa_cuota: str = Field(None, alias="tasa_cuota")
    importe: str = Field(None, alias="importe")
    base: str = Field(None, alias="base")
    impuesto: str = Field(None, alias="impuesto")
    factor: str = Field(None, alias="factor")
    codigo_multiple: str = Field(None, alias="codigo_multiple")


class Retencion(BaseModel):
    tasa_cuota: str = Field(None, alias="tasa_cuota")
    importe: str = Field(None, alias="importe")
    base: str = Field(None, alias="base")
    impuesto: str = Field(None, alias="impuesto")
    factor: str = Field(None, alias="factor")
    codigo_multiple: str = Field(None, alias="codigo_multiple")

class ImpuestoRetencionLocal(BaseModel):
    codigo_multiple: Optional[str] = Field(None, alias="condigo_multiple")
    importe: Optional[str] = Field(None, alias="importe")
    imp_loc_retenido: Optional[str] = Field(None, alias="imp_loc_retenido")
    tasa_retencion: Optional[str] = Field(None, alias="tasa_retencion")

class GeneralPublicData(BaseModel):
    meses: Optional[str] = Field(None, alias="meses")
    perioricidad: Optional[str] = Field(None, alias="perioricidad")
    year: Optional[str] = Field(None, alias="year")


class CuentaTerceros(BaseModel):
    rfc: str = Field(None, alias="rfc")
    name: str = Field(None, alias="name")
    address: str = Field(None, alias="address")
    regimen_fiscal: str = Field(None, alias="regimen_fiscal")


class AddendaValue(BaseModel):
    key: str = Field(None, alias="key")
    value: str = Field(None, alias="value")


class FixedData(BaseModel):
    estado: str = Field(None, alias="estado")
    colonia: str = Field(None, alias="colonia")
    codigo_postal: str = Field(None, alias="codigo_postal")
    calle: str = Field(None, alias="calle")
    localidad: str = Field(None, alias="localidad")
    municipio: str = Field(None, alias="municipio")
    numero_interior: str = Field(None, alias="numero_interior")
    numero_exterior: str = Field(None, alias="numero_exterior")
    pais: str = Field(None, alias="pais")
    regimen_fiscal: str = Field(None, alias="regimen_fiscal")
    usocfdi_sat: str = Field(None, alias="usocfdi_sat")
    name: str = Field(None, alias="name")
    rfc: str = Field(None, alias="rfc")
    short_name: str = Field(None, alias="short_name")


class Body(BaseModel):
    objeto_impuesto: str = Field(None, alias="objeto_impuesto")
    comentario: str = Field(None, alias="comentario")
    cuenta_predial: str = Field(None, alias="cuenta_predial")
    cantidad: str = Field(None, alias="cantidad")
    concepto: str = Field(None, alias="concepto")
    importe: str = Field(None, alias="importe")
    precio_unitario: str = Field(None, alias="precio_unitario")
    unidad_medida_m_u: str = Field(None, alias="unidad_medida_m_u")
    producto_servicio: str = Field(None, alias="producto_servicio")
    unidad_medida: str = Field(None, alias="unidad_medida")
    descripcion: str = Field(None, alias="descripcion")
    descuento: str = Field(None, alias="descuento")
    renglon: str = Field(None, alias="renglon")
    cuenta_terceros: Optional[CuentaTerceros] = Field(
        default={}, alias="cuenta_terceros"
    )
    traslado: Optional[List[Traslado]] = Field(None, alias="traslado")
    retencion: Optional[List[Retencion]] = Field(None, alias="retencion")
    addenda_body: Optional[List[AddendaValue]] = Field(None, alias="addenda_body")


class RelatedCFDI(BaseModel):
    uuid_postmark: str = Field(None, alias="uuid_postmark")
    relation_type: str = Field(None, alias="relation_type")


class Header(BaseModel):
    total: str = Field(None, alias="total")
    subtotal: str = Field(None, alias="subTotal")
    tipo_cambio: str = Field(None, alias="tipo_cambio")
    observaciones: str = Field(None, alias="observaciones")
    moneda: str = Field(None, alias="moneda")
    iva: str = Field(None, alias="iva")
    sociedad: str = Field(None, alias="sociedad")
    ivapct: str = Field(None, alias="ivapct")
    descuento: str = Field(None, alias="descuento")
    forma_pago: str = Field(None, alias="forma_pago")
    metodo_pago: str = Field(None, alias="metodo_pago")
    id_direccion_emision: str = Field(None, alias="id_direccion_emision")
    regimen_fiscal_emisor: str = Field(None, alias="regimen_fiscal_emisor")
    lugar_expedicion: str = Field(None, alias="lugar_expedicion")
    num_cta_pago: str = Field(None, alias="num_cta_pago")
    ri: str = Field(None, alias="ri")
    residencia_fiscal: str = Field(None, alias="residencia_fiscal")
    id_externo: str = Field(None, alias="id_externo")
    total_traslados: str = Field(None, alias="total_traslados")
    total_retenidos: str = Field(None, alias="total_retenidos")
    incluir_domicilio_pdf: str = Field(None, alias="incluir_domicilio_pdf")
    addenda_header: Optional[List[AddendaValue]] = Field(
        default=[], alias="addenda_header"
    )
    data_general_data: Optional[GeneralPublicData] = Field(
        default={}, alias="data_general_data"
    )
    fixed_data: Optional[FixedData] = Field(None, alias="fixed_data")
    traslado: Optional[List[Traslado]] = Field(None, alias="traslado")
    retencion: Optional[List[Retencion]] = Field(default=[], alias="retencion")
    related_cfdi: Optional[List[RelatedCFDI]] = Field(default=[], alias="related_cfdi")
    domicilio_fiscal_receptor: str = Field(None, alias="domicilio_fiscal_receptor")    
    serie: str = Field(None, alias="serie")
    num_reg_id_trib: str = Field(None, alias="num_reg_id_trib")
    retencion_local : Optional[ImpuestoRetencionLocal] = Field(default={}, alias="impuesto_local")
    manual_send: bool = Field(default=False, alias="manual_send")
    condicion_pago: str = Field(None, alias="condicion_pago")
    format_stamp: bool = Field(default=False, alias="format_stamp")
    request_input_id: str = Field(None, alias="request_input_id")

class ElectronicPostmarkSend(BaseModel):
    electronic_postmark_id: str = Field(None, alias="electronic_postmark_id")
    cfdi_id: str = Field(None, alias="cfdi_id")
    tracking_folio: str = Field(None, alias="tracking_folio")


class XmlSet(BaseModel):
    header: Optional[Header] = Field(None, alias="header")
    body: Optional[List[Body]] = Field(None, alias="body")
    electronic_postmark: Optional[ElectronicPostmarkSend] = Field(
        None, alias="electronic_postmark"
    )
