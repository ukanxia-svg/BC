from sqlalchemy import select, Table, MetaData, func
import sqlalchemy as sa
from ..base_repository import BaseRepository
from domain.entities.invoice.invoices import Invoices
from domain.entities.invoice.invoice_details import InvoiceDetails
from domain.repositories.credit.credit import CreditNoteInvoice
from domain.entities.filter import FilterBilling
from datetime import datetime
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.object_status import ObjectStatus

from domain.entities.invoice.general_public import GeneralPublic
from domain.entities.customers.customers import Customers
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.entities.filter import FilterInvoiceForCFDIRelationship
from domain.utils.constants import SCHEMA_BILLING


class InvoiceRepository(BaseRepository):

    def __init__(self, model, session) -> None:
        super().__init__(model, session)
        self.metadata = MetaData()
        self.session_manager = session

    def insert(self, data_entity):
        self.session_manager.session.add(data_entity)

    def get_invoice_detail_by_invoice_id(self, invoice_id):

        invoice_detail = InvoiceDetails.__table__
        stmt = (
            select(
                invoice_detail.c.invoice_id,
                invoice_detail.c.invoice_detail_id,
                invoice_detail.c.quantity,
                invoice_detail.c.unit_price,
                invoice_detail.c.total,
                invoice_detail.c.description,
                invoice_detail.c.iva_amount,
                invoice_detail.c.ieps_amount,
                invoice_detail.c.iva_amount_withheld,
                invoice_detail.c.cat_claveunidad_sat_id,
                invoice_detail.c.cat_producto_servicio_id,
                invoice_detail.c.ieps_cat_taxes_id,
                invoice_detail.c.withheld_iva_cat_taxes_id,
                invoice_detail.c.cuenta_predial_numero,
                invoice_detail.c.objeto_impuesto,
                invoice_detail.c.discount,
                invoice_detail.c.numero_identificacion,
                invoice_detail.c.object_status_id,
            )
            .select_from(invoice_detail)
            .where(invoice_detail.c.invoice_id == invoice_id)
        )
        results = self.session.session.execute(stmt).fetchall()
        return results

    def get_invoices_base_all(self):
        invoices = Invoices.__table__
        invoice_fixed_data = Table(
            "invoice_fixed_data",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )

        general_public = Table(
            "general_public",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )

        invoice_details = Table(
            "invoice_details",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )

        cat_moneda_sat = Table(
            "cat_moneda_sat",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )
        cat_formapago_sat = Table(
            "cat_formapago_sat",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )
        cat_metodopago_sat = Table(
            "cat_metodopago_sat",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )

        cat_usocfdi_sat = Table(
            "cat_usocfdi_sat",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )

        cat_iva = Table(
            "cat_taxes",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )

        cat_ieps = Table(
            "cat_taxes",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )
        cat_witheld = Table(
            "cat_taxes",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )

        stmt = (
            select(
                invoice_details.c.invoice_id,
                invoices.c.folio,
                invoices.c.customer_id,
                invoices.c.date_invoice,
                invoices.c.subtotal,
                invoices.c.total,
                invoices.c.iva_amount,
                invoices.c.observations,
                invoices.c.cost_center,
                invoice_fixed_data.c.rfc,
                invoice_fixed_data.c.name,
                invoice_fixed_data.c.short_name,
                general_public.c.year,
                cat_moneda_sat.c.c_moneda,
                cat_moneda_sat.c.name.label("moneda_name"),
                cat_moneda_sat.c.short_name,
                cat_metodopago_sat.c.metodopago_sat,
                cat_metodopago_sat.c.name.label("metodo_pago_name"),
                cat_formapago_sat.c.formapago_sat,
                cat_formapago_sat.c.name.label("forma_pago_name"),
                cat_usocfdi_sat.c.usocfdi_sat,
                cat_usocfdi_sat.c.name.label("uso_cfdi_name"),
                cat_iva.c.name.label("cat_iva_name"),
                func.count(invoice_details.c.invoice_id).label("number_of_details"),
                func.array_agg(
                    func.json_build_object(
                        "quantity",
                        invoice_details.c.quantity,
                        "unit_price",
                        invoice_details.c.unit_price,
                        "description",
                        invoice_details.c.description,
                        "numero_identificacion",
                        invoice_details.c.numero_identificacion,
                        "discount",
                        invoice_details.c.discount,
                        "cuenta_predial_numero",
                        invoice_details.c.cuenta_predial_numero,
                        "objeto_impuesto",
                        invoice_details.c.objeto_impuesto,
                    )
                ).label("invoice_details"),
            )
            .select_from(
                invoices.join(
                    invoice_fixed_data,
                    invoices.c.invoice_id == invoice_fixed_data.c.invoice_id,
                )
                .outerjoin(
                    general_public,
                    invoices.c.invoice_id == general_public.c.document_id,
                )
                .join(
                    invoice_details,
                    invoices.c.invoice_id == invoice_details.c.invoice_id,
                )
                .join(
                    cat_moneda_sat,
                    cat_moneda_sat.c.cat_moneda_sat_id == invoices.c.cat_moneda_sat_id,
                )
                .join(
                    cat_formapago_sat,
                    cat_formapago_sat.c.cat_formapago_sat_id
                    == invoices.c.cat_formapago_sat_id,
                )
                .join(
                    cat_metodopago_sat,
                    cat_metodopago_sat.c.cat_metodopago_sat_id
                    == invoices.c.cat_metodopago_sat_id,
                )
                .join(
                    cat_usocfdi_sat,
                    cat_usocfdi_sat.c.cat_usocfdi_sat_id
                    == invoice_fixed_data.c.cat_usocfdi_sat_id,
                )
                .join(cat_iva, cat_iva.c.cat_tax_id == invoices.c.iva_cat_taxes_id)
            )
            .group_by(
                invoice_details.c.invoice_id,
                invoices.c.folio,
                invoices.c.customer_id,
                invoices.c.date_invoice,
                invoices.c.subtotal,
                invoices.c.total,
                invoices.c.iva_amount,
                invoices.c.observations,
                invoices.c.cost_center,
                invoice_fixed_data.c.rfc,
                invoice_fixed_data.c.name,
                invoice_fixed_data.c.short_name,
                general_public.c.year,
                cat_moneda_sat.c.c_moneda,
                cat_moneda_sat.c.name,
                cat_moneda_sat.c.short_name,
                cat_metodopago_sat.c.metodopago_sat,
                cat_metodopago_sat.c.name,
                cat_formapago_sat.c.formapago_sat,
                cat_formapago_sat.c.name,
                cat_usocfdi_sat.c.usocfdi_sat,
                cat_usocfdi_sat.c.name,
                cat_iva.c.name,
            )
        )

        results = self.session.session.execute(stmt).fetchall()
        return results

    def get_invoices_for_credit_notes(self, filter: FilterBilling):
        cat_moneda_sat = Table(
            "cat_moneda_sat",
            self.metadata,
            autoload_with=self.session.session.bind,
            schema=SCHEMA_BILLING,
        )
        query = select(
                    Invoices.invoice_id,
                    Invoices.folio,
                    Invoices.customer_id,
                    Invoices.object_status_id,
                    Invoices.company_id,
                    Invoices.subsidiary_id,
                    Invoices.product_id,
                    Invoices.date_invoice,
                    Invoices.date_create,
                    Invoices.date_upgrade, 
                    Invoices.subtotal, 
                    Invoices.total, 
                    Invoices.iva_amount, 
                    Invoices.ieps_amount, 
                    Invoices.iva_amount_withheld, 
                    Invoices.iva_cat_taxes_id, 
                    Invoices.ieps_cat_taxes_id, 
                    Invoices.withheld_iva_cat_taxes_id, 
                    Invoices.cat_metodopago_sat_id, 
                    Invoices.cat_formapago_sat_id, 
                    Invoices.cat_moneda_sat_id, 
                    Invoices.business_area, 
                    Invoices.observations, 
                    Invoices.exchange_rate, 
                    Invoices.payment_condition, 
                    Invoices.cost_center, 
                    Invoices.is_electronic, 
                    Invoices.requesting_user,
                    Invoices.discount, 
                    Invoices.cat_invoice_outer_id_id,
                    Customers.short_name,
                    cat_moneda_sat.c.c_moneda
                ).join(
                    ObjectStatus, Invoices.object_status_id == ObjectStatus.object_status_id, isouter=True
                ).join(
                    Customers, Invoices.customer_id == Customers.customer_id, isouter=True
                ).join(
                    cat_moneda_sat, Invoices.cat_moneda_sat_id == cat_moneda_sat.c.cat_moneda_sat_id, isouter=True
                ).where(ObjectStatus.cat_status_id == filter.cat_status_id)

        if filter.invoice_id != None:
            query = query.where(Invoices.invoice_id == filter.invoice_id)
        if filter.customer_id != None:
            query = query.where(Invoices.customer_id == filter.customer_id)
        if filter.company_id != None:
            query = query.where(Invoices.company_id == filter.company_id)
        if filter.date_init != None:
            date = datetime.strptime(filter.date_init, "%d/%m/%Y").date()
            query = query.where(Invoices.date_invoice >= date)
        if filter.date_end != None:
            date = datetime.strptime(filter.date_end, "%d/%m/%Y").date()
            query = query.where(Invoices.date_invoice <= date)

        return self.session.session.exec(query).all()

    def get_object_status_ids(self):
        query = select(
            ObjectStatus.object_status_id,
            CatStatus.name
        ).join(
            CatStatus, ObjectStatus.cat_status_id == CatStatus.cat_status_id, isouter=True
        )

        return self.session.session.exec(query).mappings().all()

    def get_relationship_cfdi_filter(self, filter: FilterInvoiceForCFDIRelationship):
        query = (
            select(
                Invoices.folio,
                Invoices.date_invoice,
                Customers.short_name,
                Invoices.invoice_id,
            )
            .join(Customers, Invoices.customer_id == Customers.customer_id)
            .where(
                Invoices.date_invoice.between(
                    filter.date_invoice_start, filter.date_invoice_end
                )
            )
            .limit(5)
        )

        invoice_results = self.session_manager.session.exec(query).all()

        final_results = []
        for invoice_result in invoice_results:
            invoice_id = invoice_result.invoice_id
            electronic_postmark = self.session_manager.session.exec(
                select(ElectronicPostmark.tracking_folio).where(
                    ElectronicPostmark.invoice_id == invoice_id
                )
            ).first()

            tracking_folio = (
                electronic_postmark.tracking_folio
                if electronic_postmark
                else "No encontrado"
            )
            final_results.append(
                {
                    "folio": invoice_result.folio,
                    "date_invoice": invoice_result.date_invoice,
                    "short_name": invoice_result.short_name,
                    "tracking_folio": tracking_folio,
                }
            )

        return final_results
