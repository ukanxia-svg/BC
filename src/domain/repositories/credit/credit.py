import pendulum
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.credit.credit import (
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
from sqlmodel import select, distinct
from datetime import datetime
from domain.strategies.catalogs.cat_custumers import CatCustomerStratergy
from domain.strategies.catalogs.cat_moneda_credit_notes_sat_strategy import (
    CatMonedaCreditNotesSATStrategy,
)
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.strategies.catalogs.cat_tax_strategy import CatTaxStrategy
from domain.strategies.catalogs.companies_stratergy import CompanyStratergy
from domain.strategies.catalogs.object_status_join_strategy import (
    CombinedStatusJoinStrategy,
)
from domain.strategies.credit_note_fixed_data_strategy import (
    CreditNoteFixedDataStrategy,
)
from domain.strategies.credit_note_invoice_strategy import CreditNoteInvoiceStrategy
from domain.utils.constants import TZ
from domain.utils.query_builder import QueryBuilder, apply_strategies, configure_query
from domain.strategies.credit_note_strategy import CreditNoteStrategy
from domain.entities.catalogs.cat_series import CatSeries
from domain.entities.companies.company import Company
from domain.utils.status_enums import NotasDeCredito


class CreditNoteRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def create_credit_note(self, credit_note: CreditNote, usuario: str) -> CreditNote:
        credit_note.updated_by = usuario
        credit_note.created_by = usuario
        credit_note.created_at = pendulum.now(tz=TZ)
        credit_note.updated_at = pendulum.now(tz=TZ)
        credit_note.credit_note_date = pendulum.now(tz=TZ)
        credit_note.object_status_id = NotasDeCredito.PENDIENTE_DE_RELACIONAR.value
        self.session_manager.session.add(credit_note)

    def credit_note_add(self, creditNote: CreditNote, usuario):
        creditNote.updated_by = usuario
        creditNote.created_by = usuario
        creditNote.created_at = pendulum.now(tz=TZ)
        creditNote.updated_at = pendulum.now(tz=TZ)
        creditNote.credit_note_date = pendulum.now(tz=TZ)
        creditNote.object_status_id = NotasDeCredito.PENDIENTE_DE_RELACIONAR.value

        self.session_manager.session.add(creditNote)

    def credit_note_search(self, filter: FilterCreditNotes, isAFilteredSearch):
        strategiesCreditNote = [
            CompanyStratergy(),
            CatMonedaCreditNotesSATStrategy(),
            CombinedStatusJoinStrategy(),
            CatCustomerStratergy(),
            CatTaxStrategy(),
            CreditNoteInvoiceStrategy(),
            CreditNoteFixedDataStrategy(),
        ]

        query_builder = configure_query(filter, strategiesCreditNote, CreditNote)

        query_builder.add_select_columns(
            distinct(CreditNote.credit_note_id),
            CreditNote.number,
            CreditNote.credit_note_date,
            CreditNote.created_at,
            CreditNote.iva_cat_taxes_id,
            CreditNote.iva_amount,
            CatStatus.name,
            CreditNote.company_id,
            Company.company_id,
            Company.name,
            Company.short_name,
            CreditNoteFixedData.name,
            CreditNoteFixedData.short_name,
            Invoices.folio,
            CatMonedaSat.c_moneda,
            CatMonedaSat.short_name,
            CatMonedaSat.cat_moneda_sat_id,
            CatTaxes.tax_percentage.label("iva_tax_percentage"),
            CreditNoteDetail.withheld_iva_cat_taxes_id,
            CatTaxes.name.label("iva_retenido_name"),
            CreditNote.iva_amount_withheld,
            CreditNoteDetail.ieps_cat_taxes_id,
            ElectronicPostmark.tracking_folio,
            ElectronicPostmark.uuid_postmark,
        )

        query = query_builder.build()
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
                query = query.where(filter.status == CatStatus.object_status_id)
            if filter.subtotal_start != None:
                query = query.where(CreditNote.subtotal >= filter.subtotal_start)
            if filter.subtotal_end != None:
                query = query.where(CreditNote.subtotal <= filter.subtotal_end)
            # if filter.tax != None:
            #     query = query.where(CreditNote.iva_amount == filter.tax)
            if filter.total != None:
                query = query.where(CreditNote.total == filter.total)
            if filter.currency != None:
                query = query.where(filter.currency == CatMonedaSat.cat_moneda_sat_id)
            if filter.uuid_postmark != None:
                query = query.where(
                    ElectronicPostmark.uuid_postmark == filter.uuid_postmark
                )

        from sqlalchemy.dialects import postgresql

        compiled_stmt = query.compile(
            dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}
        )

        return self.session_manager.session.execute(query).all()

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
