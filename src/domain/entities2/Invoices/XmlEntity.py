from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Traslado:
    tasa_cuota: Optional[str] = None
    importe: Optional[str] = None
    base: Optional[str] = None
    impuesto: Optional[str] = None
    factor: Optional[str] = None
    codigo_multiple: Optional[str] = None


@dataclass
class Retencion:
    tasa_cuota: Optional[str] = None
    importe: Optional[str] = None
    base: Optional[str] = None
    impuesto: Optional[str] = None
    factor: Optional[str] = None
    codigo_multiple: Optional[str] = None


@dataclass
class ImpuestoRetencionLocal:
    codigo_multiple: Optional[str] = None
    importe: Optional[str] = None
    imp_loc_retenido: Optional[str] = None
    tasa_retencion: Optional[str] = None


@dataclass
class GeneralPublicData:
    meses: Optional[str] = None
    perioricidad: Optional[str] = None
    year: Optional[str] = None


@dataclass
class CuentaTerceros:
    rfc: Optional[str] = None
    name: Optional[str] = None
    address: Optional[str] = None
    regimen_fiscal: Optional[str] = None


@dataclass
class AddendaValue:
    key: Optional[str] = None
    value: Optional[str] = None


@dataclass
class FixedData:
    estado: Optional[str] = None
    colonia: Optional[str] = None
    codigo_postal: Optional[str] = None
    calle: Optional[str] = None
    localidad: Optional[str] = None
    municipio: Optional[str] = None
    numero_interior: Optional[str] = None
    numero_exterior: Optional[str] = None
    pais: Optional[str] = None
    regimen_fiscal: Optional[str] = None
    usocfdi_sat: Optional[str] = None
    name: Optional[str] = None
    rfc: Optional[str] = None
    short_name: Optional[str] = None


@dataclass
class Body:
    objeto_impuesto: Optional[str] = None
    comentario: Optional[str] = None
    cuenta_predial: Optional[str] = None
    cantidad: Optional[str] = None
    concepto: Optional[str] = None
    importe: Optional[str] = None
    precio_unitario: Optional[str] = None
    unidad_medida_m_u: Optional[str] = None
    producto_servicio: Optional[str] = None
    unidad_medida: Optional[str] = None
    descripcion: Optional[str] = None
    descuento: Optional[str] = None
    renglon: Optional[str] = None
    cuenta_terceros: Optional[CuentaTerceros] = field(default_factory=CuentaTerceros)
    traslado: Optional[List[Traslado]] = field(default_factory=list)
    retencion: Optional[List[Retencion]] = field(default_factory=list)
    addenda_body: Optional[List[AddendaValue]] = field(default_factory=list)


@dataclass
class RelatedCFDI:
    uuid_postmark: Optional[str] = None
    relation_type: Optional[str] = None


@dataclass
class Header:
    total: Optional[str] = None
    subtotal: Optional[str] = None
    tipo_cambio: Optional[str] = None
    observaciones: Optional[str] = None
    moneda: Optional[str] = None
    iva: Optional[str] = None
    sociedad: Optional[str] = None
    ivapct: Optional[str] = None
    descuento: Optional[str] = None
    forma_pago: Optional[str] = None
    metodo_pago: Optional[str] = None
    id_direccion_emision: Optional[str] = None
    regimen_fiscal_emisor: Optional[str] = None
    lugar_expedicion: Optional[str] = None
    num_cta_pago: Optional[str] = None
    ri: Optional[str] = None
    residencia_fiscal: Optional[str] = None
    id_externo: Optional[str] = None
    total_traslados: Optional[str] = None
    total_retenidos: Optional[str] = None
    incluir_domicilio_pdf: Optional[str] = None
    addenda_header: List[AddendaValue] = field(default_factory=list)
    data_general_data: Optional[GeneralPublicData] = field(default_factory=GeneralPublicData)
    fixed_data: Optional[FixedData] = None
    traslado: List[Traslado] = field(default_factory=list)
    retencion: List[Retencion] = field(default_factory=list)
    related_cfdi: List[RelatedCFDI] = field(default_factory=list)
    domicilio_fiscal_receptor: Optional[str] = None
    serie: Optional[str] = None
    num_reg_id_trib: Optional[str] = None
    retencion_local: Optional[ImpuestoRetencionLocal] = field(default_factory=ImpuestoRetencionLocal)
    manual_send: bool = False
    condicion_pago: Optional[str] = None
    format_stamp: bool = False
    request_input_id: Optional[str] = None


@dataclass
class ElectronicPostmarkSend:
    electronic_postmark_id: Optional[str] = None
    cfdi_id: Optional[str] = None
    tracking_folio: Optional[str] = None


@dataclass
class XmlEntity:
    header: Optional[Header] = None
    body: Optional[List[Body]] = field(default_factory=list)
    electronic_postmark: Optional[ElectronicPostmarkSend] = None
