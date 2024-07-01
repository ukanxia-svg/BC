import pendulum
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.credit.credit import (
    CfdisRelationship,
    CreditNote,
    CreditNoteDetail,
    CreditNoteFixedData,
    CreditNoteInvoice,
)
from domain.entities.customers.customers import Customers
from domain.entities.filter import FilterCreditNotes, FilterBilling
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.entities.invoice.invoices import Invoices
from domain.entities.credit.credit import CreditNoteFixedData, CreditNoteInvoice
from domain.entities.catalogs.cat_tiporelacion_sat import CatTiporelacionSat
from domain.entities.credit.tiporelacion_document_type import TiporelacionDocumentType
from sqlmodel import select
from sqlalchemy import MetaData, Table, alias, and_, distinct, func, or_
from datetime import datetime
from domain.utils.constants import SCHEMA_BILLING, TZ, CatTypeTaxes
from domain.utils.query_builder import QueryBuilder, apply_strategies
from domain.strategies.credit_note_strategy import CreditNoteStrategy
from domain.entities.catalogs.cat_series import CatSeries
from domain.entities.companies.company import Company
from domain.utils.status_enums import NotasDeCredito


class CreditNoteRepository:
    def create_table(self, tableName):
        return Table(
            tableName,
            self.metadata,
            autoload_with=self.session_manager.session.bind,
            schema=SCHEMA_BILLING,
        )

    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
        self.metadata = MetaData()

    def credit_note_add(self, creditNote: CreditNote, usuario):
        creditNote.updated_by = usuario
        creditNote.created_by = usuario
        creditNote.created_at = pendulum.now(tz=TZ)
        creditNote.updated_at = pendulum.now(tz=TZ)
        creditNote.credit_note_date = pendulum.now(tz=TZ)
        creditNote.object_status_id = NotasDeCredito.PENDIENTE_DE_RELACIONAR.value

        self.session_manager.session.add(creditNote)

    def credit_note_search(self, filter: FilterCreditNotes, isAFilteredSearch):
        Companies = self.create_table("companies")
        ObjectStatus = self.create_table("object_status")
        CatStatus = self.create_table("cat_status")
        Currency = self.create_table("cat_moneda_sat")
        ElectronicPostmark = self.create_table("electronic_postmark")

        ieps_taxes_alias = alias(CatTaxes)
        iva_retenido_taxes_alias = alias(CatTaxes)
        iva_taxes_alias = alias(CatTaxes)

        query = (
            select(
                distinct(CreditNote.credit_note_id),
                CreditNote.number,
                CreditNote.credit_note_date,
                CreditNote.created_at,
                CatStatus.c.name,
                CreditNote.company_id,
                Companies.c.name,
                Companies.c.short_name,
                CreditNoteFixedData.name,
                CreditNoteFixedData.short_name,
                Invoices.folio,
                Currency.c.c_moneda,
                Currency.c.short_name,
                CreditNote.iva_tax_id,
                CreditNote.tax_amount,
                iva_taxes_alias.c.tax_percentage.label("iva_tax_percentage"),
                CreditNote.tax_id_withheld,
                iva_retenido_taxes_alias.c.name.label("iva_retenido_name"),
                CreditNote.tax_amount_withheld,
                CreditNote.ieps_tax_id,
                ieps_taxes_alias.c.name.label("ieps_name"),
                ElectronicPostmark.c.tracking_folio,
                ElectronicPostmark.c.uuid_postmark,
            )
            .join(
                Companies, Companies.c.company_id == CreditNote.company_id, isouter=True
            )
            .join(
                CreditNoteFixedData,
                CreditNote.credit_note_id == CreditNoteFixedData.credit_note_id,
                isouter=True,
            )
            .join(
                CreditNoteInvoice,
                CreditNote.credit_note_id == CreditNoteInvoice.credit_note_id,
                isouter=True,
            )
            .join(
                Invoices,
                CreditNoteInvoice.invoice_id == Invoices.invoice_id,
                isouter=True,
            )
            .join(
                ObjectStatus,
                CreditNote.object_status_id == ObjectStatus.c.object_status_id,
            )
            .join(
                CatStatus,
                ObjectStatus.c.cat_status_id == CatStatus.c.cat_status_id,
                isouter=True,
            )
            .join(
                Currency,
                CreditNote.moneda_sat_id == Currency.c.cat_moneda_sat_id,
            )
            .join(Customers, Customers.customer_id == CreditNote.customer_id)
            .join(
                ElectronicPostmark,
                ElectronicPostmark.c.cfdi_id == Invoices.invoice_id,
            )
            .join(
                ieps_taxes_alias,
                and_(
                    ieps_taxes_alias.c.cat_tax_id == CreditNote.ieps_tax_id,
                    ieps_taxes_alias.c.cat_type_tax_id
                    == CatTypeTaxes.IEPS_TAX_ID.value,
                ),
                isouter=True,
            )
            .join(
                iva_retenido_taxes_alias,
                and_(
                    iva_retenido_taxes_alias.c.cat_tax_id == CreditNote.tax_id_withheld,
                    iva_retenido_taxes_alias.c.cat_type_tax_id
                    == CatTypeTaxes.IVA_RETENIDO_TAX_ID.value,
                ),
                isouter=True,
            )
            .join(
                iva_taxes_alias,
                and_(
                    iva_taxes_alias.c.cat_tax_id == CreditNote.iva_tax_id,
                    iva_taxes_alias.c.cat_type_tax_id == CatTypeTaxes.IVA_TAX_ID.value,
                ),
                isouter=True,
            )
            .where(
                or_(
                    and_(
                        CreditNote.ieps_tax_id != None,
                        CreditNote.ieps_tax_id == ieps_taxes_alias.c.cat_tax_id,
                    ),
                    and_(
                        CreditNote.tax_id_withheld != None,
                        CreditNote.tax_id_withheld
                        == iva_retenido_taxes_alias.c.cat_tax_id,
                    ),
                    and_(
                        CreditNote.iva_tax_id != None,
                        CreditNote.iva_tax_id == iva_taxes_alias.c.cat_tax_id,
                    ),
                )
            )
        )

        if isAFilteredSearch:
            if filter.company_id:
                query = query.where(CreditNote.company_id == filter.company_id)
            if filter.credit_note_folio_start:
                query = query.where(CreditNote.number >= filter.credit_note_folio_start)
            if filter.credit_note_folio_end:
                query = query.where(CreditNote.number <= filter.credit_note_folio_end)
            if filter.date_init:
                date = datetime.strptime(filter.date_init, "%d/%m/%Y").date()
                query = query.where(CreditNote.credit_note_date >= date)
            if filter.date_end:
                date = datetime.strptime(filter.date_end, "%d/%m/%Y").date()
                query = query.where(CreditNote.credit_note_date <= date)
            if filter.customer_ids != None:
                query = query.where(
                    CreditNote.customer_id.in_(filter.customer_ids.split(","))
                )
            if filter.client_names != None:
                query = query.where(Customers.name.in_(filter.client_names.split(",")))
            if filter.client_short_names != None:
                query = query.where(
                    Customers.short_name.in_(filter.client_short_names.split(","))
                )
            if filter.status != None:
                query = query.where(filter.status == ObjectStatus.c.object_status_id)
            if filter.subtotal_start != None:
                query = query.where(CreditNote.subtotal >= filter.subtotal_start)
            if filter.subtotal_end != None:
                query = query.where(CreditNote.subtotal <= filter.subtotal_end)
            # if filter.tax != None:
            #     query = query.where(CreditNote.tax_amount == filter.tax)
            if filter.total != None:
                query = query.where(CreditNote.total == filter.total)
            if filter.currency != None:
                query = query.where(filter.currency == Currency.c.cat_moneda_sat_id)
            if filter.uuid_postmark != None:
                query = query.where(
                    ElectronicPostmark.c.uuid_postmark == filter.uuid_postmark
                )

        return self.session_manager.session.exec(query).all()

    def credit_note_cfdi_search(self, filter: FilterBilling, isAFilteredSearch):
        CatRegimenFiscalSat = self.create_table("cat_regimenfiscal_sat")

        query = (
            select(
                CreditNote.credit_note_id,
                CreditNote.number,
                CreditNote.credit_note_date,
                CreditNote.object_status_id,
                Invoices.folio,
                CatRegimenFiscalSat.c.short_name,
            )
            .join(
                CreditNoteInvoice,
                CreditNote.credit_note_id == CreditNoteInvoice.credit_note_id,
                isouter=True,
            )
            .join(
                CreditNoteFixedData,
                CreditNote.credit_note_id == CreditNoteFixedData.credit_note_id,
                isouter=True,
            )
            .join(
                CatRegimenFiscalSat,
                CreditNoteFixedData.cat_regimenfiscal_sat_id
                == CatRegimenFiscalSat.c.cat_regimenfiscal_sat_id,
                isouter=True,
            )
            .join(
                Invoices,
                Invoices.invoice_id == CreditNoteInvoice.invoice_id,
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
                date = datetime.strptime(filter.date_init, "%d/%m/%Y").date()
                query = query.where(CreditNote.created_at >= date)
            if filter.date_end:
                date = datetime.strptime(filter.date_end, "%d/%m/%Y").date()
                query = query.where(CreditNote.created_at <= date)

        return self.session_manager.session.exec(query).all()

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
                TiporelacionDocumentType.cat_document_type_id == cat_document_type_id
            )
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

    def update_by_postmark(self, cfdi_id, postmark_date, folio):
        table = CreditNote
        query_builder = QueryBuilder(table)
        query_builder.add_select_columns(CreditNote.credit_note_id, CreditNote)

        query_builder.add_condition_if_present(CreditNote.credit_note_id, cfdi_id)
        query = query_builder.build()
        credit_results = self.session_manager.session.execute(query).mappings().all()
        credit_id = None
        for credit_result in credit_results:
            credit_instance = self.session_manager.session.get(
                CreditNote, credit_result["credit_note_id"]
            )
            credit_id = credit_result["credit_note_id"]
            if credit_instance:
                credit_instance.credit_note_date = postmark_date
                credit_instance.number = folio

        self.session_manager.session.commit()
        query = query_builder.build()

        table = CreditNoteFixedData
        strategies = [CreditNoteStrategy()]
        query_builder = QueryBuilder(table)

        apply_strategies(query_builder, strategies, table)
        query_builder.add_join(
            Company,
            CreditNote.company_id == Company.company_id,
            is_outer=True,
        )
        query_builder.add_join(
            CatSeries,
            CreditNote.cat_serie_id == CatSeries.cat_serie_id,
            is_outer=True,
        )
        query_builder.add_select_columns(
            CreditNote.number,
            CreditNoteFixedData,
            Company.short_name.label("company_short_name"),
            CatSeries.short_name.label("cat_series_short_name"),
        )
        query_builder.add_condition_if_present(CreditNote.credit_note_id, credit_id)
        query = query_builder.build()
        return query


class CreditNoteDetailRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def credit_note_detail_add(self, creditNoteDetail: CreditNoteDetail, usuario):
        creditNoteDetail.updated_by = usuario
        creditNoteDetail.created_by = usuario
        creditNoteDetail.created_at = pendulum.now(tz=TZ)
        creditNoteDetail.updated_at = pendulum.now(tz=TZ)

        self.session_manager.session.add(creditNoteDetail)


class CreditNoteFixedDataRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def credit_note_fixed_data_add(
        self, creditNoteFixedData: CreditNoteFixedData, usuario
    ):
        creditNoteFixedData.updated_by = usuario
        creditNoteFixedData.created_by = usuario
        creditNoteFixedData.created_at = pendulum.now(tz=TZ)
        creditNoteFixedData.updated_at = pendulum.now(tz=TZ)

        self.session_manager.session.add(creditNoteFixedData)

    def update_by_postmark(self, data):
        query = select(CreditNoteFixedData).where(
            CreditNoteFixedData.credit_note_fixed_data_id
            == data.CreditNoteFixedData.credit_note_fixed_data_id
        )
        deletedData = self.session_manager.session.exec(query).one()

        self.session_manager.session.delete(deletedData)
        self.session_manager.session.add(data.CreditNoteFixedData)


class CreditNoteInvoiceRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def add_credit_note_invoince(self, creditNoteInvoice: CreditNoteInvoice, usuario):
        creditNoteInvoice.updated_by = usuario
        creditNoteInvoice.created_by = usuario
        creditNoteInvoice.created_at = pendulum.now(tz=TZ)
        creditNoteInvoice.updated_at = pendulum.now(tz=TZ)

        self.session_manager.session.add(creditNoteInvoice)

    def get_balance_invoice_credit_note(self, invoice_id):
        query = select(
            func.sum(CreditNoteInvoice.total_related).label("total_related")
        ).where(CreditNoteInvoice.invoice_id == invoice_id)

        balance = self.session_manager.exec(query).one_or_none()

        if balance:
            balance = round(balance.total_related, 2) if balance.total_related else 0
        else:
            balance = 0

        return balance
