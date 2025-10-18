from decimal import Decimal
import pendulum
from sqlalchemy import cast
from sqlalchemy.orm import aliased
from typing import TYPE_CHECKING

from domain.entities.catalogs.cat_claveunidad_sat import CatClaveunidadSat
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.catalogs.cat_productos_servicios_sat import (
    CatProductosServiciosSat,
)
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.cat_usocfdi_sat import CatUsocfdiSat
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.subjects import Subjects
from domain.entities.companies.subsidiary import Subsidiaries
from domain.entities.credit.credit import (
    CfdisRelationship,
    CreditNote,
    CreditNoteDetail,
    CreditNoteFixedData,
    CreditNoteInvoice,
)
from domain.entities.customers.customers import (
    Customers, SharedCustomers, CustomerNames
)
from domain.entities.filter import (
    FilterBilling, FilterBillingCreditNotes, FilterCreditNotes
)
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.entities.invoice.invoice_fix_data import InvoiceFixData
from domain.entities.invoice.invoices import Invoices
from domain.entities.credit.credit import CreditNoteFixedData, CreditNoteInvoice
from domain.entities.catalogs.cat_tiporelacion_sat import CatTiporelacionSat
from domain.entities.credit.tiporelacion_document_type import TiporelacionDocumentType
from sqlmodel import case, or_, select, func, and_, String
from datetime import datetime
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.utils.constants import TZ
from domain.utils.query_builder import QueryBuilder, apply_strategies
from domain.strategies.credit_note_strategy import CreditNoteStrategy
from domain.entities.catalogs.cat_series import CatSeries
from domain.entities.companies.company import Company
from domain.utils.responses import PaginationTest
from domain.utils.rounder import to_decimal_with_two_places
from domain.utils.status_enums import DocumentTypes, Facturas, Generico, NotasDeCredito
from infrastructure.session_manager import SessionManager
from sqlalchemy import cast, literal, update
from domain.entities.catalogs.cat_documents_type import GeneralDocument

DATE_FORMAT = "%d/%m/%Y"
ENV_CANCELACION_ID = NotasDeCredito.ENV_CANCELACION.value

class CreditNoteRepository: 
    def __init__(self, session_manager) -> None: 
        self.session_manager = session_manager

    def create_credit_note(self, credit_note: CreditNote) -> CreditNote: 
        credit_note.created_at = pendulum.now(tz=TZ)
        credit_note.credit_note_date = pendulum.now(TZ).start_of('day')
        credit_note.object_status_id = NotasDeCredito.PENDIENTE_DE_RELACIONAR.value
        self.session_manager.session.add(credit_note)

    def credit_note_add(self, creditNote: CreditNote):
        creditNote.created_at = pendulum.now(tz=TZ)
        creditNote.credit_note_date = pendulum.now(TZ).start_of('day')
        creditNote.object_status_id = NotasDeCredito.PENDIENTE_DE_RELACIONAR.value
        self.session_manager.session.add(creditNote)
    
    def get_credit_note_status(self, credit_note_id): 
        query = select(CreditNote.object_status_id).where(
            CreditNote.credit_note_id == credit_note_id
        )
        results = self.session_manager.session.exec(query).first()
        
        if results is None:
            return None
        else:
            return results
        
    def _get_last_postmark_by_cfdi_subquery(self, *, where_clauses=(), prefix="any"):
        ranked_postmarks_sub = (
            select(
                ElectronicPostmark.cfdi_id.label("cfdi_id"),
                ElectronicPostmark.tracking_folio.label(f"tracking_folio_{prefix}"),
                func.upper(cast(ElectronicPostmark.uuid_postmark, String)).label(f"uuid_{prefix}"),
                ElectronicPostmark.document_name.label(f"document_name_{prefix}"),
                ElectronicPostmark.postmark_date.label(f"postmark_date_{prefix}"),
                ElectronicPostmark.error.label(f"error_{prefix}"),
                func.row_number()
                    .over(
                        partition_by=ElectronicPostmark.cfdi_id,
                        order_by=ElectronicPostmark.postmark_date.desc(),
                    )
                    .label("rownum"),
            )
        )
        if where_clauses:
            ranked_postmarks_sub = ranked_postmarks_sub.where(*where_clauses)
        ranked_postmarks_sub = ranked_postmarks_sub.subquery()

        return (
            select(
                ranked_postmarks_sub.c.cfdi_id,
                getattr(ranked_postmarks_sub.c, f"tracking_folio_{prefix}"),
                getattr(ranked_postmarks_sub.c, f"uuid_{prefix}"),
                getattr(ranked_postmarks_sub.c, f"document_name_{prefix}"),
                getattr(ranked_postmarks_sub.c, f"postmark_date_{prefix}"),
                getattr(ranked_postmarks_sub.c, f"error_{prefix}"),
            )
            .where(ranked_postmarks_sub.c.rownum == 1) 
            .subquery()
        )
    
    def _pick_latest_postmark_col(self, cancel_status_id, last_alta_subq, last_any_subq, base_name: str, label_name: str):
        ep_col = {
            "tracking_folio": ElectronicPostmark.tracking_folio,
            "uuid": func.upper(cast(ElectronicPostmark.uuid_postmark, String)),
            "document_name": ElectronicPostmark.document_name,
        }[base_name]

        return func.coalesce(
            case(
                (CreditNote.object_status_id == cancel_status_id, getattr(last_alta_subq.c, f"{base_name}_alta")),
                else_=getattr(last_any_subq.c, f"{base_name}_any"),
            ),
            ep_col
        ).label(label_name)



    def credit_note_search(self, filter: FilterCreditNotes, page: int, page_size: int): 
        CatTaxesIva = aliased(CatTaxes, name="cat_taxes_iva")
        CatTaxesIeps = aliased(CatTaxes, name="cat_taxes_ieps")
        CatTaxesWithheldIva = aliased(CatTaxes, name="cat_taxes_withheld_iva")
        
        document_type = DocumentTypes.NOTA_CREDITO.value

        last_postmark_event_subquery = self._get_last_postmark_by_cfdi_subquery(
            where_clauses=(ElectronicPostmark.cat_document_type_id == document_type,),
            prefix="any",
        )

        last_active_alta_postmark_subquery = self._get_last_postmark_by_cfdi_subquery(
            where_clauses=(
                ElectronicPostmark.operation_type == "ALTA",
                ElectronicPostmark.object_status_id == Generico.ACTIVO.value,
                ElectronicPostmark.cat_document_type_id == document_type,
            ),
            prefix="alta",
        )
        
        related_credit_note_fixdata = (
            select(
                CfdisRelationship.document_id.label("credit_note_id_2"),
                func.string_agg(func.coalesce(CreditNoteFixedData.formatted_folio, 'SIN FOLIO'), ", ").label("related_documents"),
            )
            .outerjoin(CreditNoteFixedData, CfdisRelationship.related_document_id == CreditNoteFixedData.credit_note_id)
            .group_by(CfdisRelationship.document_id)
        ).subquery()
        
        query = (
            select(
                CreditNote.credit_note_id.label("id"),
                CreditNote.number,
                CreditNote.credit_note_date.label("fecha"),
                CreditNote.iva_amount,
                CreditNote.company_id,
                CreditNote.object_status_id,
                CreditNote.subtotal,
                CreditNote.total,
                CreditNote.amount_retained,
                CreditNote.date_cancel,
                CatStatus.name.label("estatus"),
                Company.name.label("company"),
                Company.short_name.label("short_name_company"),
                Company.issuing_company_id,
                Customers.name.label("customer_name"),
                CreditNoteFixedData.name.label("company_name"),
                CreditNoteFixedData.short_name.label("cliente_short_name"),
                CreditNoteFixedData.formatted_folio.label("folio_NC"),
                CatMonedaSat.short_name.label("moneda"),
                CatMonedaSat.cat_moneda_sat_id,
                CatMonedaSat.short_name.label("cat_moneda_sat_name"),
                CatTaxes.name.label("iva_name"),
                CreditNote.iva_amount_withheld,
                CreditNoteDetail.ieps_amount,
                CreditNote.iva_cat_taxes_id,
                CreditNoteDetail.ieps_cat_taxes_id,
                CreditNoteDetail.withheld_iva_cat_taxes_id,
                func.string_agg(InvoiceFixData.formatted_folio, ", ").label("folio_factura"),
                related_credit_note_fixdata.c.related_documents.label("related_documents"),
                CatTaxesIva.tax_number.label("iva_number"),
                CatTaxesIva.tax_percentage.label("iva_percentage"),
                CatTaxesIeps.tax_number.label("ieps_number"),
                CatTaxesIeps.tax_percentage.label("ieps_percentage"),
                CatTaxesWithheldIva.tax_number.label("withheld_iva_number"),
                CatTaxesWithheldIva.tax_percentage.label("withheld_iva_percentage"),

                self._pick_latest_postmark_col(
                    ENV_CANCELACION_ID, last_active_alta_postmark_subquery, last_postmark_event_subquery,
                    "tracking_folio", "tracking_folio"
                ),
                self._pick_latest_postmark_col(
                    ENV_CANCELACION_ID, last_active_alta_postmark_subquery, last_postmark_event_subquery,
                    "uuid", "uuid_postmark"
                ),
                self._pick_latest_postmark_col(
                    ENV_CANCELACION_ID, last_active_alta_postmark_subquery, last_postmark_event_subquery,
                    "document_name", "document_name"
                ),

                ElectronicPostmark.object_status_id.label("estatus_docs"),
                
            )
            .select_from(CreditNote)
            .join(CreditNoteDetail, CreditNote.credit_note_id == CreditNoteDetail.credit_note_id)
            .join(CreditNoteFixedData, CreditNote.credit_note_id == CreditNoteFixedData.credit_note_id)
            .join(CreditNoteInvoice, CreditNote.credit_note_id == CreditNoteInvoice.credit_note_id)
            .join(InvoiceFixData, CreditNoteInvoice.invoice_id == InvoiceFixData.invoice_id)
            .join(CfdisRelationship, CreditNote.credit_note_id == CfdisRelationship.document_id, isouter=True)
            .join(related_credit_note_fixdata, related_credit_note_fixdata.c.credit_note_id_2 == CreditNote.credit_note_id, isouter=True)
            .join(
                ElectronicPostmark,
                (CreditNote.credit_note_id == ElectronicPostmark.cfdi_id)
                & (ElectronicPostmark.cat_document_type_id == document_type),
                isouter=True,
            )
   

            .join(last_postmark_event_subquery, last_postmark_event_subquery.c.cfdi_id == CreditNote.credit_note_id, isouter=True)
            .join(last_active_alta_postmark_subquery, last_active_alta_postmark_subquery.c.cfdi_id == CreditNote.credit_note_id, isouter=True)
            .join(ObjectStatus, CreditNote.object_status_id == ObjectStatus.object_status_id)
            .join(CatStatus, ObjectStatus.cat_status_id == CatStatus.cat_status_id)
            .join(Company, CreditNote.company_id == Company.company_id)
            .join(CatMonedaSat, CreditNote.moneda_sat_id == CatMonedaSat.cat_moneda_sat_id)
            .join(CatTaxes, CreditNote.iva_cat_taxes_id == CatTaxes.cat_tax_id)
            .outerjoin(
                Customers,
                func.trim(func.upper(Customers.short_name)) == func.trim(func.upper(CreditNoteFixedData.short_name))
            )
            .outerjoin(CatTaxesIva, CreditNote.iva_cat_taxes_id == CatTaxesIva.cat_tax_id)
            .outerjoin(CatTaxesIeps, CreditNoteDetail.ieps_cat_taxes_id == CatTaxesIeps.cat_tax_id)
            .outerjoin(CatTaxesWithheldIva, CreditNoteDetail.withheld_iva_cat_taxes_id == CatTaxesWithheldIva.cat_tax_id)
            .group_by(
                CreditNote.credit_note_id,
                CreditNote.number,
                CreditNote.credit_note_date,
                CreditNote.iva_amount,
                CreditNote.company_id,
                CreditNote.object_status_id,
                CreditNote.subtotal,
                CreditNote.total,
                CreditNote.amount_retained,
                CreditNote.date_cancel,
                CreditNoteFixedData.name,
                CreditNoteFixedData.short_name,
                CreditNoteFixedData.formatted_folio,
                CatStatus.name,
                Company.name,
                Company.short_name,
                Company.issuing_company_id,
                Customers.name, 
                CatMonedaSat.short_name,
                CatMonedaSat.cat_moneda_sat_id,
                CatTaxes.name,
                CreditNote.iva_amount_withheld,
                CreditNoteDetail.ieps_amount,
                CreditNote.iva_cat_taxes_id,
                CreditNoteDetail.ieps_cat_taxes_id,
                CreditNoteDetail.withheld_iva_cat_taxes_id,
                related_credit_note_fixdata.c.related_documents,
                CatTaxesIva.tax_number,
                CatTaxesIva.tax_percentage,
                CatTaxesIeps.tax_number,
                CatTaxesIeps.tax_percentage,
                CatTaxesWithheldIva.tax_number,
                CatTaxesWithheldIva.tax_percentage,
                ElectronicPostmark.object_status_id,
                ElectronicPostmark.tracking_folio,
                ElectronicPostmark.uuid_postmark,
                ElectronicPostmark.document_name,
                last_postmark_event_subquery.c.tracking_folio_any,
                last_postmark_event_subquery.c.uuid_any,
                last_postmark_event_subquery.c.document_name_any,
                last_active_alta_postmark_subquery.c.tracking_folio_alta,
                last_active_alta_postmark_subquery.c.uuid_alta,
                last_active_alta_postmark_subquery.c.document_name_alta,
            )
        )

        query = self._apply_credit_note_filters(query, filter) 
        
        pagination = PaginationTest( 
            session=self.session_manager.session,
            query=query,
            page=page,
            per_page=page_size,
        )
        
        credit_note_list = []
        for credit_note in pagination.items:
            credit_note_data = credit_note._asdict()
            credit_note_list.append(credit_note_data)

        result = {
            "total_records": pagination.total_records,
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total_pages": pagination.total_pages,
            "next_page": pagination.next_page,
            "prev_page": pagination.prev_page,
            "has_next": pagination.has_next,
            "has_prev": pagination.has_prev,
            "data": credit_note_list if credit_note_list else [],
        }
        return result
    
    def _apply_credit_note_filters(self, query, filter):
        def apply_in_filter(query, field, values):
            if values is not None:
                value_list = [v.strip() for v in values.split(",")]
                query = query.where(field.in_(value_list))
            return query

        query = apply_in_filter(query, CreditNote.company_id, filter.company_id)
        query = apply_in_filter(query, CreditNote.customer_id, filter.customer_ids)
        query = apply_in_filter(query, CreditNoteFixedData.customer_integration_id, filter.customer_integration_ids)
        query = apply_in_filter(query, CatMonedaSat.cat_moneda_sat_id, filter.currency)
        query = apply_in_filter(query, ObjectStatus.object_status_id, filter.status)

        if filter.credit_note_folio_start and filter.credit_note_folio_end:
            query = query.where(ElectronicPostmark.tracking_folio.between(
                int(filter.credit_note_folio_start), int(filter.credit_note_folio_end)))
        elif filter.credit_note_folio_start:
            query = query.where(ElectronicPostmark.tracking_folio == int(filter.credit_note_folio_start))

        if filter.date_init:
            date = datetime.strptime(filter.date_init, DATE_FORMAT).date()
            query = query.where(CreditNote.credit_note_date >= date)

        if filter.date_end:
            date = datetime.strptime(filter.date_end, DATE_FORMAT).date()
            query = query.where(CreditNote.credit_note_date <= date)

        if filter.customer_ids is not None:
            customer_ids_list = [c.strip() for c in filter.customer_ids.split(",")]
            query = query.where(CreditNote.customer_id.in_(customer_ids_list))

        if filter.customer_integration_ids is not None:
            ids = [c.strip() for c in filter.customer_integration_ids.split(",")]
            query = query.where(CreditNoteFixedData.customer_integration_id.in_(ids))

        if filter.currency is not None:
            ids = [c.strip() for c in filter.currency.split(",")]
            query = query.where(CatMonedaSat.cat_moneda_sat_id.in_(ids))

        if filter.status is not None:
            ids = [c.strip() for c in filter.status.split(",")]
            query = query.where(ObjectStatus.object_status_id.in_(ids))

        if filter.client_names is not None:
            ids = [s.strip() for s in filter.client_names.split(",") if s.strip()]
            query = query.where(CreditNote.customer_id.in_(ids))


        if filter.client_short_names is not None:
            names = [n.strip() for n in filter.client_short_names.split(",")]
            query = query.where(Customers.short_name.in_(names))

        if filter.subtotal_start is not None:
            query = query.where(CreditNote.subtotal >= filter.subtotal_start)

        if filter.subtotal_end is not None:
            query = query.where(CreditNote.subtotal <= filter.subtotal_end)

        if filter.tax is not None:
            query = query.where(CreditNote.iva_amount == filter.tax)

        if filter.total is not None:
            query = query.where(CreditNote.total == filter.total)

        if filter.uuid_postmark is not None:
            query = query.where(ElectronicPostmark.uuid_postmark == filter.uuid_postmark)

        query = query.where(CreditNote.subsidiary_id == filter.subsidiary_id)

        return query
    
    def get_search_credit_notes_invoices(self, filter: FilterCreditNotes): 
        CatTaxesIva = aliased(CatTaxes, name="cat_taxes_iva")
        CatTaxesIeps = aliased(CatTaxes, name="cat_taxes_ieps")
        CatTaxesWithheldIva = aliased(CatTaxes, name="cat_taxes_withheld_iva")

        document_type = DocumentTypes.NOTA_CREDITO.value
        
        credit_note_invoices_subquery = (
            select(
                CreditNoteInvoice.credit_note_id,
                func.json_agg(
                    func.json_build_object(
                        "credit_note_invoice_id",
                        CreditNoteInvoice.credit_note_invoice_id,
                        "invoice_id",
                        CreditNoteInvoice.invoice_id,
                        "subtotal_related",
                        CreditNoteInvoice.subtotal_related,
                        "tax_related",
                        CreditNoteInvoice.tax_related,
                        "total_related",
                        CreditNoteInvoice.total_related,
                        "folio_factura",
                        InvoiceFixData.formatted_folio,
                        "subtotal_factura",
                        Invoices.subtotal,
                        "total_factura",
                        Invoices.total,
                        "fecha",
                        Invoices.date_invoice,
                    )
                ).label("credit_note_invoices"),
            )
            .join(Invoices, CreditNoteInvoice.invoice_id == Invoices.invoice_id)
            .join(InvoiceFixData, Invoices.invoice_id == InvoiceFixData.invoice_id, isouter=True)
            .group_by(CreditNoteInvoice.credit_note_id)
            .subquery()
        )

        query = (
            select(
                CreditNote.credit_note_id.label("id"),
                CreditNote.number,
                CreditNote.created_at,
                CreditNote.iva_amount,
                CreditNote.company_id,
                CreditNote.object_status_id,
                CreditNote.credit_note_date,
                CreditNote.exchange_rate,
                CreditNote.subtotal,
                CreditNote.total,
                CreditNote.amount_retained,
                CreditNote.cost_center,
                CreditNote.comments,
                CreditNote.cost_center_description,
                Subjects.name.label("motivos"),
                CatSeries.long_name.label("serie"),
                CatStatus.name.label("estatus"),
                Company.name.label("company"),
                Company.short_name.label("short_name_company"),
                Company.issuing_company_id,
                CreditNoteFixedData.name.label("cliente_name"),
                CreditNoteFixedData.short_name.label("cliente_short_name"),
                CreditNoteFixedData.formatted_folio.label("folio_NC"),
                CreditNoteFixedData.formatted_folio,
                CreditNoteFixedData.rfc.label("rfc_client"),
                CreditNoteFixedData.domicilio,
                CreditNoteInvoice.subtotal_related,
                CreditNoteFixedData.usocfdi_sat.label("uso_fdi"),
                Invoices.subtotal.label("subtotal_factura"),
                Invoices.total.label("total_factura"),
                CatRegimenfiscalSat.name.label("regimen_fiscal"),
                CatMonedaSat.c_moneda.label("moneda_simbolo"),
                CatMonedaSat.short_name.label("moneda"),
                CatMonedaSat.cat_moneda_sat_id,
                CatTaxes.tax_percentage.label("iva_tax_percentage"),
                CreditNoteDetail.withheld_iva_cat_taxes_id,
                CreditNoteDetail.description,
                CatTaxes.name.label("iva_name"),
                CreditNote.iva_amount_withheld,
                CreditNoteDetail.ieps_amount,
                ElectronicPostmark.tracking_folio,
                ElectronicPostmark.uuid_postmark,
                Subsidiaries.name.label("subsidiary"),
                CatFormaPagoSat.name.label("forma_pago"),
                CatMetodoPagoSat.name.label("metodo_pago"),
                CatProductosServiciosSat.descripcion.label("producto_servicio"),
                CatClaveunidadSat.description.label("clave_unidad"),
                CreditNote.iva_cat_taxes_id,
                CreditNoteDetail.ieps_cat_taxes_id,
                CreditNoteDetail.withheld_iva_cat_taxes_id,
                CatTaxesIva.tax_number.label("iva_number"),
                CatTaxesIva.tax_percentage.label("iva_percentage"),
                CatTaxesIeps.tax_number.label("ieps_number"),
                CatTaxesIeps.tax_percentage.label("ieps_percentage"),
                CatTaxesWithheldIva.tax_number.label("withheld_iva_number"),
                CatTaxesWithheldIva.tax_percentage.label("withheld_iva_percentage"),
                credit_note_invoices_subquery.c.credit_note_invoices,
            )
            .join(Company, CreditNote.company_id == Company.company_id, isouter=True)
            .join(CatMonedaSat, CreditNote.moneda_sat_id == CatMonedaSat.cat_moneda_sat_id, isouter=True)
            .join(ObjectStatus, CreditNote.object_status_id == ObjectStatus.object_status_id, isouter=True)
            .join(CatStatus, ObjectStatus.cat_status_id == CatStatus.cat_status_id, isouter=True)
            .join(Customers, CreditNote.customer_id == Customers.customer_id, isouter=True)
            .join(CreditNoteInvoice, CreditNote.credit_note_id == CreditNoteInvoice.credit_note_id)
            .join(Invoices, CreditNoteInvoice.invoice_id == Invoices.invoice_id)
            .join(
                ElectronicPostmark,
                (CreditNote.credit_note_id == ElectronicPostmark.cfdi_id)
                & (ElectronicPostmark.cat_document_type_id == document_type),
                isouter=True,
            )
            .join(CreditNoteFixedData, CreditNote.credit_note_id == CreditNoteFixedData.credit_note_id, isouter=True)
            .join(CatRegimenfiscalSat, CreditNoteFixedData.cat_regimenfiscal_sat_id == CatRegimenfiscalSat.cat_regimenfiscal_sat_id, isouter=True)
            .join(CatUsocfdiSat, CreditNoteFixedData.cat_usocfdi_sat_id == CatUsocfdiSat.cat_usocfdi_sat_id, isouter=True)
            .join(CreditNoteDetail, CreditNote.credit_note_id == CreditNoteDetail.credit_note_id)
            .join(CatProductosServiciosSat, CreditNoteDetail.cat_producto_servicio_id == CatProductosServiciosSat.cat_producto_servicio_id)
            .join(CatClaveunidadSat, CreditNoteDetail.cat_claveunidad_sat_id == CatClaveunidadSat.cat_claveunidad_sat_id)
            .join(Subsidiaries, CreditNote.subsidiary_id == Subsidiaries.subsidiary_id, isouter=True)
            .join(CatFormaPagoSat, CreditNote.cat_formapago_sat_id == CatFormaPagoSat.cat_formapago_sat_id, isouter=True)
            .join(Subjects, CreditNote.subject_id == Subjects.subject_id, isouter=True)
            .join(CatSeries, CreditNote.cat_serie_id == CatSeries.cat_serie_id, isouter=True)
            .join(CatMetodoPagoSat, CreditNote.cat_metodopago_sat_id == CatMetodoPagoSat.cat_metodopago_sat_id, isouter=True)
            .join(CatTaxes, CreditNote.iva_cat_taxes_id == CatTaxes.cat_tax_id)
            .outerjoin(CatTaxesIva, CreditNote.iva_cat_taxes_id == CatTaxesIva.cat_tax_id)
            .outerjoin(CatTaxesIeps, CreditNoteDetail.ieps_cat_taxes_id == CatTaxesIeps.cat_tax_id)
            .outerjoin(CatTaxesWithheldIva, CreditNoteDetail.withheld_iva_cat_taxes_id == CatTaxesWithheldIva.cat_tax_id)
            .outerjoin(
                credit_note_invoices_subquery,
                CreditNote.credit_note_id
                == credit_note_invoices_subquery.c.credit_note_id,
            )
            .where(CreditNote.credit_note_id == filter.credit_note_id)
        )
        
        return self.session_manager.session.exec(query).all()
    
        
    def credit_note_cfdi_search(self, filter: FilterBillingCreditNotes, isAFilteredSearch, page: int, page_size: int):
        query = (
            select(
                CreditNote.credit_note_id.label("id"),
                CreditNote.number,
                CreditNote.subtotal,
                CreditNote.iva_amount,
                CreditNote.total,
                CreditNote.credit_note_date.label("fecha"),
                CatRegimenfiscalSat.short_name.label("regimen_fiscal"),
                CreditNoteFixedData.rfc,
                CreditNoteFixedData.name.label("cliente"),
                CatStatus.name.label("estatus"),
                CreditNoteFixedData.formatted_folio.label("folio_NC"),
                ElectronicPostmark.tracking_folio,
                ElectronicPostmark.uuid_postmark,
                CatMonedaSat.short_name.label("currency"),
            )
            .join(
                Company, CreditNote.company_id == Company.company_id,
                isouter=True,    
            )
            .join(
                Customers, CreditNote.customer_id == Customers.customer_id,
                isouter=True,
            )
            .join(
                CreditNoteFixedData, CreditNote.credit_note_id == CreditNoteFixedData.credit_note_id,
                isouter=True,
            )
            .join(
                CatRegimenfiscalSat, CreditNoteFixedData.cat_regimenfiscal_sat_id == CatRegimenfiscalSat.cat_regimenfiscal_sat_id,
                isouter=True,
            )
            .join(
                ObjectStatus, CreditNote.object_status_id == ObjectStatus.object_status_id,
                isouter=True,
            )
            .where(
                (CreditNote.object_status_id == NotasDeCredito.RELACIONADA.value)
            )
            .join(
                CatStatus, ObjectStatus.cat_status_id == CatStatus.cat_status_id,
                isouter=True, 
            )
            .join(
                CreditNoteInvoice, CreditNote.credit_note_id == CreditNoteInvoice.credit_note_id,
                isouter=True,
            )
            .join(
                Invoices, CreditNoteInvoice.invoice_id == Invoices.invoice_id,
                isouter=True,
            )
            .join(
                ElectronicPostmark, CreditNote.credit_note_id == ElectronicPostmark.cfdi_id,
                isouter=True,
            )
            .where(
                ElectronicPostmark.operation_type == "ALTA",
                ElectronicPostmark.uuid_postmark != None,
                ElectronicPostmark.object_status_id == Generico.ACTIVO.value
            )
            .join(
                CatMonedaSat,
                CreditNote.moneda_sat_id == CatMonedaSat.cat_moneda_sat_id,
                isouter=True,
            )
        )

        if isAFilteredSearch:
            if filter.company_id:
                query = query.where(CreditNote.company_id == filter.company_id)
            if filter.subsidiary_id:
                query = query.where(CreditNote.subsidiary_id == filter.subsidiary_id)
            if filter.customer_id:
                query = query.where(CreditNote.customer_id == filter.customer_id)
            if filter.date_init:
                date = datetime.strptime(filter.date_init, DATE_FORMAT).date()
                query = query.where(CreditNote.credit_note_date >= date)
            if filter.date_end:
                date = datetime.strptime(
                    filter.date_end + " 23:59:59.999999-0600", "%d/%m/%Y %H:%M:%S.%f%z"
                )
                query = query.where(CreditNote.credit_note_date <= date)

        pagination = PaginationTest(
            session=self.session_manager.session,
            query=query,
            page=page,
            per_page=page_size,
        )
        
        credit_note_list = []
        for credit_note in pagination.items:
            credit_note_data = credit_note._asdict()
            credit_note_list.append(credit_note_data)

        result = {
            "total_records": pagination.total_records,
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total_pages": pagination.total_pages,
            "next_page": pagination.next_page,
            "prev_page": pagination.prev_page,
            "has_next": pagination.has_next,
            "has_prev": pagination.has_prev,
            "data": credit_note_list if credit_note_list else []
        }
        return result
            

    def get_tipo_relacion_by_document_type(self, cat_document_type_id):
        query = (
            select(
                CatTiporelacionSat.cat_tiporelacion_sat_id,
                CatTiporelacionSat.tiporelacion_sat,
                CatTiporelacionSat.description,
            )
            .join(
                TiporelacionDocumentType,
                TiporelacionDocumentType.cat_tiporelacion_sat_id
                == CatTiporelacionSat.cat_tiporelacion_sat_id,
            )
            .where(
                and_(
                    TiporelacionDocumentType.cat_document_type_id == cat_document_type_id,
                    TiporelacionDocumentType.object_status_id == Generico.ACTIVO.value,
                )
            )
            .order_by(CatTiporelacionSat.tiporelacion_sat.asc())
        )

        results = self.session_manager.session.exec(query).all()

        formatted_relations = [
            {
                "cat_tiporelacion_sat_id": row.cat_tiporelacion_sat_id,
                "tiporelacion_sat": row.tiporelacion_sat,
                "relation": f"{row.tiporelacion_sat} - {row.description}",
            }
            for row in results
        ]

        return formatted_relations if results else None

    def update_by_postmark(self, cfdi_id, date_cancel, folio, user, operation_type):
        credit_id = self._update_credit_note(cfdi_id, date_cancel, folio, user, operation_type)
        self._update_credit_note_fixed_data(cfdi_id, credit_id, user)
        return self._build_final_query(credit_id)


    def _update_credit_note(self, cfdi_id, date_cancel, folio, user, operation_type):
        query_builder = QueryBuilder(CreditNote)
        query_builder.add_select_columns(CreditNote.credit_note_id, CreditNote)
        query_builder.add_condition_if_present(CreditNote.credit_note_id, cfdi_id)
        credit_results = self.session_manager.session.execute(query_builder.build()).mappings().all()

        credit_id = None
        for credit_result in credit_results:
            credit_instance = self.session_manager.session.get(CreditNote, credit_result["credit_note_id"])
            credit_id = credit_result["credit_note_id"]
            if credit_instance:
                self._set_credit_instance_fields(credit_instance, folio, user, operation_type, date_cancel)
                if operation_type == "BAJA":
                    self._process_invoices(cfdi_id)
        return credit_id


    def _set_credit_instance_fields(self, credit_instance, folio, user, operation_type, date_cancel):
        credit_instance.number = folio
        credit_instance.updated_by = user
        credit_instance.object_status_id = (
            NotasDeCredito.CANCELADO.value if operation_type == "BAJA" else NotasDeCredito.RELACIONADA.value
        )
        credit_instance.updated_at = pendulum.now(TZ).start_of("day")
        if operation_type == "BAJA":
            credit_instance.date_cancel = pendulum.parse(date_cancel)


    def _process_invoices(self, cfdi_id):
        invoice_query = QueryBuilder(CreditNoteInvoice)
        invoice_query.add_select_columns(CreditNoteInvoice.credit_note_id, CreditNoteInvoice)
        invoice_query.add_condition_if_present(CreditNoteInvoice.credit_note_id, cfdi_id)
        credit_note_invoices = self.session_manager.session.execute(invoice_query.build()).mappings().all()

        for credit_note_invoice in credit_note_invoices:
            if credit_note_invoice:
                self._update_invoice_status(credit_note_invoice)


    def _update_invoice_status(self, credit_note_invoice):
        credit_note_invoice_instance = credit_note_invoice["CreditNoteInvoice"]
        invoice_id = credit_note_invoice_instance.invoice_id
        selected_invoice = self.session_manager.session.get(Invoices, invoice_id)
        if not selected_invoice:
            return

        from domain.repositories.invoice.invoice_repository import InvoiceBalanceRepository
        invoice_balance = InvoiceBalanceRepository(self.session_manager.session).calc_invoice_balance(invoice_id)
        if invoice_balance is None:
            return

        balance, total = invoice_balance
        balance = to_decimal_with_two_places(balance) if balance is not None else Decimal("0.00")
        total = to_decimal_with_two_places(total)
        total_invoice = to_decimal_with_two_places(selected_invoice.total)
        subtotal_invoice = to_decimal_with_two_places(selected_invoice.subtotal)

        if balance <= 0:
            selected_invoice.object_status_id = Facturas.PAGADA.value
        elif balance == subtotal_invoice or total == total_invoice:
            selected_invoice.object_status_id = Facturas.PENDIENTE_DE_PAGO.value
        elif balance < subtotal_invoice:
            selected_invoice.object_status_id = Facturas.PAGADA_PARCIALMENTE.value


    def _update_credit_note_fixed_data(self, cfdi_id, credit_id, user):
        query = select(CreditNoteFixedData).where(CreditNoteFixedData.credit_note_id == cfdi_id)
        results = self.session_manager.session.exec(query).all()
        for invoice_fixed_data_result in results:
            if invoice_fixed_data_result:
                invoice_fixed_data_result.updated_at = pendulum.now(TZ).start_of("day")
                invoice_fixed_data_result.updated_by = user


    def _build_final_query(self, credit_id):
        table = CreditNoteFixedData
        strategies = [CreditNoteStrategy()]
        query_builder = QueryBuilder(table)
        query_builder.add_select_columns(CreditNoteFixedData.credit_note_id, CreditNoteFixedData)
        query_builder.add_condition_if_present(CreditNoteFixedData.credit_note_id, credit_id)

        apply_strategies(query_builder, strategies, table)
        query_builder.add_join(Company, CreditNote.company_id == Company.company_id, is_outer=True)
        query_builder.add_join(CatSeries, CreditNote.cat_serie_id == CatSeries.cat_serie_id, is_outer=True)
        query_builder.add_select_columns(
            CreditNote.number,
            CreditNoteFixedData,
            Company.short_name.label("company_short_name"),
            CatSeries.short_name.label("cat_series_short_name"),
        )
        query_builder.add_condition_if_present(CreditNote.credit_note_id, credit_id)
        return query_builder.build()


    def force_cancel_credit_note(self, data, user):
        credit_note_id = data.get("general_cancellation_data").get("document_uuid")

        query = select(CreditNote).where(CreditNote.credit_note_id == credit_note_id)
        current_credit_note = self.session_manager.session.exec(query).one()

        current_credit_note.cancellation_user = user
        current_credit_note.date_cancel = pendulum.now(TZ).start_of('day')
        current_credit_note.cat_reasons_cancellation_id = data.get("interfactura_cancellation_data").get("cancellation_reason_uuid")
        current_credit_note.reason_cancellation_forced = data.get("interfactura_cancellation_data").get("cancellation_comments")
        current_credit_note.object_status_id = NotasDeCredito.CANCELADO.value
    
    def calc_credit_note_balance(self, credit_note_id: str):
        query = (
            select(
                func.sum(CreditNoteInvoice.total_related).label("total_related")
            )
            .where(CreditNoteInvoice.credit_note_id == credit_note_id)
        )

        total_related = self.session_manager.session.exec(query).one_or_none()
        total_related_sum = total_related if total_related else 0

        total_related_sum = Decimal(total_related_sum)

        credit_note_query = (
            select(CreditNote.total)
            .where(CreditNote.credit_note_id == credit_note_id)
        )

        credit_note_total = self.session_manager.session.exec(credit_note_query).one_or_none()
        credit_note_total_value = credit_note_total if credit_note_total else 0

        balance = round(Decimal(credit_note_total_value - total_related_sum), 2)

        return str(balance)

    def get_credit_note_for_balance_cancellation(self, filters: FilterBilling):

        cus_obj_est = aliased(ObjectStatus)
        cre_obj_est = aliased(ObjectStatus)

        CustomerState = aliased(CatStatus)
        creditState = aliased(CatStatus)

        query = (
            select(
                Subsidiaries.name.label("subsidiary"),
                Customers.short_name.label("clv_customer"),
                Customers.name.label("customer"),
                CustomerState.name.label("customer_status"),
                CatSeries.name.label("serie"),
                CreditNote.credit_note_id.label("document_id"),
                CreditNoteFixedData.formatted_folio.label("folio"),
                CatMonedaSat.name.label("currency"),
                CreditNote.total.label("amount"),
                CreditNote.antiquity_days.label("days_antiquity"),
                CreditNote.credit_note_date.label("document_date"),
                literal('').label("date_maturity"),
                CreditNote.object_status_id.label("doc_status_id"),
                creditState.name.label("doc_status"),
                CustomerNames.customer_name
            )
            .select_from(SharedCustomers)
            .join(
                Customers, Customers.customer_id == SharedCustomers.customer_id
            )
            .join(
                Subsidiaries, 
                Subsidiaries.subsidiary_id == SharedCustomers.subsidiary_id
            )
            .join(
                cus_obj_est,
                cus_obj_est.object_status_id == SharedCustomers.object_status_id
            )
            .join(CustomerState, cus_obj_est.cat_status_id == CustomerState.cat_status_id)
            .join(CreditNote, and_(
                SharedCustomers.customer_id == CreditNote.customer_id,
                SharedCustomers.subsidiary_id == CreditNote.subsidiary_id
            ))
            .join(
                CatMonedaSat, 
                CreditNote.moneda_sat_id == CatMonedaSat.cat_moneda_sat_id
            )
            .join(
                CatSeries, 
                CreditNote.cat_serie_id == CatSeries.cat_serie_id
            )
            .join(
                cre_obj_est,
                cre_obj_est.object_status_id == CreditNote.object_status_id
            )
            .join(
                creditState,
                cre_obj_est.cat_status_id == creditState.cat_status_id
            )
            .join(
                CreditNoteFixedData,
                CreditNote.credit_note_id == CreditNoteFixedData.credit_note_id,
            )
            .join(
                CustomerNames,
                CustomerNames.customer_name_id == CreditNoteFixedData.customer_name_id,
                isouter=True
            )
            .distinct() 
        )

        if filters.object_status_ids:
            query = query.where(CreditNote.object_status_id.in_(filters.object_status_ids))
        if filters.subsidiary_id:
            query = query.where(SharedCustomers.subsidiary_id == filters.subsidiary_id)
        if filters.customer_ids:
            customer_ids = filters.customer_ids

            id_list = customer_ids.split(',')

            query = query.where(SharedCustomers.customer_id.in_(id_list))
        if filters.date_init:
            date_init = datetime.strptime(filters.date_init, "%d/%m/%Y").date()
            date_end = (
                datetime.strptime(filters.date_end, "%d/%m/%Y").date() 
                if filters.date_end 
                else datetime.now().date()
            )
            query = query.where(
                func.date(CreditNote.credit_note_date).between(date_init, date_end)
            )
        '''Se usa folio_invoice_init para folio de nota de credito'''
        if filters.folio_invoice_init:
            query = query.filter(
                cast(CreditNoteFixedData.formatted_folio, String).like(f'%{filters.folio_invoice_init}%')
            )
        if filters.amount_end:
            initial = filters.amount_init if filters.amount_init else 0
            query = query.where(
                CreditNote.total.between(initial, filters.amount_end)
            )

        subquery = query.subquery()

        count_query = (
            select( subquery.c.doc_status.label("status"), 
                func.count().label("count")
            )
        )

        if filters.object_status_ids:
            count_query = (
                select(
                    subquery.c.doc_status.label("status"), func.count().label("count")
                )
                .where(subquery.c.doc_status_id.in_(filters.object_status_ids))
                .group_by(subquery.c.doc_status)
            )
        
        results = self.session_manager.session.exec(count_query).all()

        count_subquery = count_query.subquery()

        total_count_query = select(func.sum(count_subquery.c.count).label("total_count"))
        total_count = self.session_manager.session.execute(total_count_query).scalar()
        
        if filters.name and filters.name != "0":
            query = query.where(CreditNote.object_status_id == filters.object_status_ids[int(filters.name)-1])

        pagination = PaginationTest(
            session=self.session_manager.session,
            query=query,
            page=int(filters.page),
            per_page=int(filters.max_rows),
        )

        credit_notes = []
        for item in pagination.items:
            credit_dict = item._asdict()
            credit_notes.append(credit_dict)

        count_dict = {status: count for status, count in results}

        updated_cn = []

        if len(credit_notes) > 0:
            for item in credit_notes:
                balance = 0

                if balance is not None and balance > 0:
                    print(doc_status)
                    print(balance)

                    item["balance"] = balance
                    updated_cn.append(item)
                else:
                    total_count -= 1
                    doc_status = item.get("doc_status")

                    if doc_status in count_dict:
                        count_dict[doc_status] = max(count_dict[doc_status] - 1, 0)

        count_list = [{"status": status, "count": count} for status, count in count_dict.items()]

        return {
            "total_records": total_count,
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total_pages": pagination.total_pages,
            "next_page": pagination.next_page,
            "prev_page": pagination.prev_page,
            "has_next": pagination.has_next,
            "has_prev": pagination.has_prev,
            "data": updated_cn,
            "count": count_list,
            "all_records": total_count,
        }

    def update_credit_note_field(self, updateData: GeneralDocument, field: str = "object_status_id"): 
        now = pendulum.now("America/Mexico_City")

        query = (
            update(CreditNote)
            .where(CreditNote.credit_note_id.in_(updateData.document_ids))
            .values({field: updateData.object_status_id, "updated_at": now})
        )

        result = self.session.execute(query)
        self.session.commit()

        return result.rowcount if result.rowcount > 0 else 0

class CreditNoteDetailRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def credit_note_detail_add(self, creditNoteDetail: CreditNoteDetail):
        creditNoteDetail.created_at = pendulum.now(tz=TZ)

        self.session_manager.session.add(creditNoteDetail)


class CreditNoteFixedDataRepository: 
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def credit_note_fixed_data_add(self, creditNoteFixedData: CreditNoteFixedData):
        creditNoteFixedData.created_at = pendulum.now(tz=TZ)

        self.session_manager.session.add(creditNoteFixedData)

    def update_by_postmark(self, data):
        query = select(CreditNoteFixedData).where(
            CreditNoteFixedData.credit_note_fixed_data_id
            == data.CreditNoteFixedData.credit_note_fixed_data_id
        )
        deletedData = self.session_manager.session.exec(query).one()

        self.session_manager.session.delete(deletedData)
        self.session_manager.session.add(data.CreditNoteFixedData)

    def update_date_sent_cancel(self, data):
        query = select(CreditNoteFixedData).where(
            CreditNoteFixedData.credit_note_id
            == data.get("general_cancellation_data").get("document_uuid")
        )
        fixed_data = self.session_manager.session.exec(query).one()
        fixed_data.date_sent_cancel = pendulum.now(tz=TZ)
        self.session_manager.session.add(fixed_data)


class CreditNoteInvoiceRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def add_credit_note_invoice(self, creditNoteInvoice: CreditNoteInvoice):
        creditNoteInvoice.created_at = pendulum.now(tz=TZ)

        self.session_manager.session.add(creditNoteInvoice)

    def get_related_amount_invoice_credit_note(self, invoice_id):
        total_related = 0
        query = select(
            func.sum(CreditNoteInvoice.total_related).label("total_related")
        ).where(CreditNoteInvoice.invoice_id == invoice_id)

        invoice_credit_note = self.session_manager.exec(query).one_or_none()

        if invoice_credit_note:
            total_related = (
                round(invoice_credit_note.total_related, 2)
                if invoice_credit_note.total_related
                else 0
            )

        return total_related
    
    def invoice_be_paid_only_with_credit_notes(self, invoice_id: str):
        sub_ep = (
            select(ElectronicPostmark.cfdi_id)
            .group_by(ElectronicPostmark.cfdi_id)
            .having(func.sum(
                case((ElectronicPostmark.operation_type == "BAJA", 1), else_=0)
            ) == 0)
            .subquery()
        )

        query = (
            select(func.coalesce(func.sum(CreditNoteInvoice.subtotal_related), 0))
            .join(CreditNote, CreditNoteInvoice.credit_note_id == CreditNote.credit_note_id)
            .join(sub_ep, CreditNote.credit_note_id == sub_ep.c.cfdi_id)  
            .where(CreditNoteInvoice.invoice_id == invoice_id)
        )

        result = self.session_manager.session.execute(query)
        total_nc_related = result.scalar()  

        return Decimal(total_nc_related)
