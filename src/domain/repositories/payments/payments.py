# from fastapi import Query
import logging
import random
import uuid
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
from math import ceil
from typing import List
from venv import logger

import pendulum
from result import Err, Ok
from sqlalchemy import Boolean, MetaData, Table, alias, cast
from sqlalchemy.orm import aliased
from sqlmodel import (String, alias, and_, asc, case, desc, extract, func,
                      literal, not_, or_, select, text, update)
from uuid_extensions import uuid7

from domain.entities.catalogs.cat_banking_institutions import \
    CatBankingInstitution
from domain.entities.catalogs.cat_concept_payment import ConceptPayment
from domain.entities.catalogs.cat_conversion_type import cat_conversion_type
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_object import CatObjects
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.cat_type_tax import CatTypeTax
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.subsidiary_companies import SubsidiaryCompanies
from domain.entities.companies.company import Company
from domain.entities.companies.subsidiary import Subsidiaries
from domain.entities.contracts.contracts import Contract
from domain.entities.credit.credit import CreditNoteInvoice
from domain.entities.customers.customers import Customers
from domain.entities.customers.customers_integration import \
    CustomersIntegration
from domain.entities.filter import FilterPaymentInvoice
from domain.entities.integration.payment_receipt import PaymentReceipt
from domain.entities.invoice.contract_invoice import ContractInvoice
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.entities.invoice.invoice_fix_data import InvoiceFixData
from domain.entities.invoice.invoices import Invoices as Invoice
from domain.entities.models import PaymentInvoice
from domain.entities.payments.bank_deposit import BankDeposit
from domain.entities.payments.payment_bank_deposit import PaymentBankDeposit
from domain.entities.payments.payment_identified import IdentifiedPayments
from domain.entities.payments.payments import Payment
from domain.entities.promissory_note.invoice_promissory_note import \
    InvoicePromissoryNote
from domain.entities.promissory_note.promissory_notes import PromissoryNote
from domain.entities.promissory_note.promissory_notes_types import \
    PromissoryNoteType
from domain.strategies.catalogs.cat_formapago_sat_strategy import \
    CatFormaPagoSATStrategy
from domain.strategies.catalogs.cat_moneda_sat_strategy import \
    CatMonedaSATStrategy
from domain.strategies.catalogs.cat_taxes_strategy import CatTaxesStrategy
from domain.strategies.catalogs.object_status_join_strategy import \
    CombinedStatusJoinStrategy
from domain.utils.constants import (MAX_ROWS, SCHEMA_BILLING, SOCIETY_DEFAULT,
                                    TZ, WITHOUT_CONTRACT, WITHOUT_FOLIO)
from domain.utils.constants import Subsidiaries as SubsidiariesConstants
from domain.utils.data_sanitization_utils import formattedStartEndDate
from domain.utils.paginate import paginate
from domain.utils.query_builder import QueryBuilder, configure_query
from domain.utils.requests import RequestRPaymentInvoice
from domain.utils.response_message import ErrorMessage
from domain.utils.responses import PaginationTest
from domain.utils.status_enums import Facturas, Generico, Pagos, PagosCopan


class CatStatusNotFoundError(Exception):
    def __init__(self, status_name):
        super().__init__(f"CatStatus '{status_name}' not found.")
        self.status_name = status_name


class CatObjectNotFoundError(Exception):
    def __init__(self, object_name):
        super().__init__(f"CatObject '{object_name}' not found.")
        self.object_name = object_name


class ObjectStatusNotFoundError(Exception):
    def __init__(self, status_name):
        super().__init__(f"ObjectStatus for '{status_name}' not found.")
        self.status_name = status_name


class BankDepositRepository:

    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
        self.logger = logging.getLogger(__name__)

    def deposit_add(self, deposit):
        self.session_manager.session.add(deposit)

    def get_payment_id(self, id: str):
        query = select(BankDeposit).where(BankDeposit.bank_deposit_id == id)
        return self.session_manager.session.exec(query).one_or_none()

    def validate_bank_deposit_exist(self, bank_deposit):
        query = (
            select(
                BankDeposit.bank_deposit_id,
                BankDeposit.reference_bankfeed,
                extract("year", BankDeposit.bank_deposit_date).label("year"),
                Subsidiaries.name,
            )
            .join(
                SubsidiaryCompanies,
                and_(
                    SubsidiaryCompanies.company_id == BankDeposit.company_id,
                    SubsidiaryCompanies.subsidiary_id == BankDeposit.subsidiary_id,
                    SubsidiaryCompanies.object_status_id == Generico.ACTIVO.value,
                ),
            )
            .join(
                Subsidiaries,
                Subsidiaries.subsidiary_id == SubsidiaryCompanies.subsidiary_id,
            )
            .where(
                and_(
                    BankDeposit.reference_bankfeed == bank_deposit.reference_bankfeed,
                    extract("year", BankDeposit.bank_deposit_date)
                    == bank_deposit.bank_deposit_date.year,
                    BankDeposit.company_id == bank_deposit.company_id,
                    BankDeposit.subsidiary_id == bank_deposit.subsidiary_id,
                )
            )
        )

        result = self.session_manager.session.exec(query).all()

        return result

    def is_valid_bank_deposit(self, payment):
        validations = [
            "company_id",
            "concept",
            "bank_deposit_date",
            "cat_formapago_sat_id",
            "total_amount",
            "cat_moneda_sat_id",
            "reference_bankfeed",
        ]
        for validation in validations:
            if not payment.get(validation):
                return {
                    "error": f"The field {validation} is missing at the payment with id {payment.get('id')}"
                }
        return True

    def get_object_status_ids(self):
        status_names = [
            "DEPURADO",
            "NO ASOCIADO",
            "TOTALMENTE TRANSFERIDO",
            "PARCIALMENTE TRANSFERIDO",
            "SIN APLICAR",
        ]
        object_name = "PAGOS COPAN"

        status_ids = {}
        for name in status_names:
            status_id = (
                self.session_manager.session.query(CatStatus.cat_status_id)
                .where(CatStatus.name == name)
                .first()
            )
            if status_id is None:
                raise CatStatusNotFoundError(f"{name} cat_status_id not found")
            status_ids[name] = status_id[0]

        object_id = (
            self.session_manager.session.query(CatObjects.cat_object_id)
            .where(CatObjects.name == object_name)
            .first()
        )
        if object_id is None:
            raise CatObjectNotFoundError(f"{object_name} cat_object_id not found")
        object_id = object_id[0]

        object_status_ids = []
        for name in status_names:
            object_status_id = (
                self.session_manager.session.query(ObjectStatus.object_status_id)
                .filter(
                    ObjectStatus.cat_object_id == object_id,
                    ObjectStatus.cat_status_id == status_ids[name],
                )
                .first()
            )
            if object_status_id is None:
                raise ObjectStatusNotFoundError(f"{name} object_status_id not found")
            object_status_ids.append(object_status_id[0])

        return object_status_ids

    def get_list_corporate_payments(self, filters, kwargs):
        try:
            (
                DEPURADO_object_status_id,
                NO_ASOCIADO_object_status_id,
                TOTALMENTE_TRANSFERIDO_object_status_id,
                PARCIALMENTE_TRANSFERIDO_object_status_id,
                SIN_APLICAR_object_status_id,
                *_,
            ) = self.get_object_status_ids()

            if filters.object_status_ids:
                object_status_ids = filters.object_status_ids
            else:
                object_status_ids = [SIN_APLICAR_object_status_id]

            query = (
                select(
                    BankDeposit.bank_deposit_id.label("id"),
                    BankDeposit.bankfeed_payment_id,
                    BankDeposit.cat_banking_institution_id,
                    BankDeposit.customer_id,
                    BankDeposit.company_id,
                    BankDeposit.concept,
                    BankDeposit.bank_account,
                    BankDeposit.bank_link,
                    BankDeposit.bank_deposit_date,
                    BankDeposit.serial_number,
                    BankDeposit.cat_formapago_sat_id,
                    BankDeposit.total_amount,
                    BankDeposit.cat_moneda_sat_id,
                    BankDeposit.reference_bankfeed,
                    BankDeposit.exchange_type,
                    BankDeposit.customers_reference_key,
                    BankDeposit.object_status_id,
                    BankDeposit.operation_number,
                    BankDeposit.banco_emisor,
                    BankDeposit.rfc_emisor,
                    BankDeposit.banco_receptor,
                    BankDeposit.rfc_receptor,
                    BankDeposit.banco_ordenante,
                    BankDeposit.rfc_ordenante,
                    CatMonedaSat.short_name.label("cat_moneda_sat_name"),
                    Company.society.label("company_name"),
                    CatBankingInstitution.short_name.label(
                        "cat_banking_institution_name"
                    ),
                    Subsidiaries.name.label("sucursal"),
                    Subsidiaries.subsidiary_id,
                    CatStatus.name.label("bank_deposit_status"),
                )
                .join(Company, BankDeposit.company_id == Company.company_id)
                .join(
                    CatMonedaSat,
                    BankDeposit.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id,
                )
                .join(
                    CatBankingInstitution,
                    BankDeposit.cat_banking_institution_id
                    == CatBankingInstitution.cat_banking_institution_id,
                )
                .join(
                    Subsidiaries,
                    BankDeposit.subsidiary_id == Subsidiaries.subsidiary_id,
                )
                .join(
                    ObjectStatus,
                    BankDeposit.object_status_id == ObjectStatus.object_status_id,
                )
                .join(CatStatus, ObjectStatus.cat_status_id == CatStatus.cat_status_id)
                .order_by(Subsidiaries.name.asc())
            ).where(BankDeposit.object_status_id.in_(object_status_ids))

            if filters.subsidiary_ids:
                query = query.where(
                    Subsidiaries.subsidiary_id.in_(filters.subsidiary_ids)
                )
            if filters.date_init:
                if filters.date_end:
                    query = query.where(
                        func.timezone(
                            "UTC",
                            BankDeposit.bank_deposit_date.op("AT TIME ZONE")(
                                "America/Mexico_City"
                            ),
                        ).between(filters.date_init, filters.date_end)
                    )
                else:
                    query = query.where(
                        func.timezone(
                            "UTC",
                            BankDeposit.bank_deposit_date.op("AT TIME ZONE")(
                                "America/Mexico_City"
                            ),
                        )
                        >= filters.date_init
                    )
            if (
                filters.amount_init or filters.amount_init == "0"
            ) or filters.amount_end:
                amount_init = (
                    Decimal(filters.amount_init) if filters.amount_init else Decimal(0)
                )
                if filters.amount_end:
                    amount_end = Decimal(filters.amount_end)
                    query = query.where(
                        BankDeposit.total_amount.between(amount_init, amount_end)
                    )
                else:
                    query = query.where(BankDeposit.total_amount >= amount_init)
            if filters.reference_bankfeed:
                query = query.filter(
                    cast(BankDeposit.reference_bankfeed, String).like(
                        f"%{filters.reference_bankfeed}%"
                    )
                )
            if filters.search_account:
                query = query.filter(
                    cast(BankDeposit.bank_account, String).like(
                        f"%{filters.search_account}%"
                    )
                )

            subquery = query.subquery()

            if filters.name and int(filters.name):
                query = query.where(
                    Subsidiaries.subsidiary_id == SubsidiariesConstants.NACIONAL.value
                )
            else:
                query = query.where(
                    Subsidiaries.subsidiary_id != SubsidiariesConstants.NACIONAL.value
                )

            count_query = select(
                case(
                    (
                        subquery.c.subsidiary_id
                        == SubsidiariesConstants.NACIONAL.value,
                        literal("Nacional"),
                    ),
                    else_=literal("Local"),
                ).label("status"),
                func.count().label("count"),
            ).group_by(
                case(
                    (
                        subquery.c.subsidiary_id
                        == SubsidiariesConstants.NACIONAL.value,
                        literal("Nacional"),
                    ),
                    else_=literal("Local"),
                )
            )

            result_subquey = (
                self.session_manager.session.exec(count_query).mappings().all()
            )

            result_dict = {row["status"]: row["count"] for row in result_subquey}

            results = [
                {"status": "Local", "count": result_dict.get("Local", 0)},
                {"status": "Nacional", "count": result_dict.get("Nacional", 0)},
            ]

            count_subquery = count_query.subquery()

            total_count_query = select(
                func.sum(count_subquery.c.count).label("total_count")
            )
            total_count = self.session_manager.session.execute(
                total_count_query
            ).scalar()

            pagination = PaginationTest(
                session=self.session_manager.session,
                query=query,
                page=int(filters.page),
                per_page=int(filters.max_rows),
            )

            payments = [item._asdict() for item in pagination.items]

            return {
                "total_records": pagination.total_records,
                "page": pagination.page,
                "per_page": pagination.per_page,
                "total_pages": pagination.total_pages,
                "next_page": pagination.next_page,
                "prev_page": pagination.prev_page,
                "has_next": pagination.has_next,
                "has_prev": pagination.has_prev,
                "data": payments,
                "count": results,
                "all_records": total_count,
            }
        except Exception as e:
            self.logger.error(f"\nError at get_list_corporate_items: {str(e)}\n")
            return {"error": str(e)}

    def get_all_payments(self, args, kwargs):
        try:
            (
                DEPURADO_object_status_id,
                NO_ASOCIADO_object_status_id,
                TOTALMENTE_TRANSFERIDO_object_status_id,
                PARCIALMENTE_TRANSFERIDO_object_status_id,
                SIN_APLICAR_object_status_id,
                *_,
            ) = self.get_object_status_ids()

            query = (
                select(
                    BankDeposit.bank_deposit_id.label("id"),
                    BankDeposit.bankfeed_payment_id,
                    BankDeposit.cat_banking_institution_id,
                    BankDeposit.customer_id,
                    BankDeposit.company_id,
                    BankDeposit.concept,
                    BankDeposit.bank_account,
                    BankDeposit.bank_link,
                    BankDeposit.bank_deposit_date,
                    BankDeposit.serial_number,
                    BankDeposit.cat_formapago_sat_id,
                    BankDeposit.total_amount,
                    BankDeposit.cat_moneda_sat_id,
                    BankDeposit.reference_bankfeed,
                    BankDeposit.exchange_type,
                    BankDeposit.customers_reference_key,
                    BankDeposit.object_status_id,
                    BankDeposit.operation_number,
                    BankDeposit.banco_emisor,
                    BankDeposit.rfc_emisor,
                    BankDeposit.banco_receptor,
                    BankDeposit.rfc_receptor,
                    BankDeposit.banco_ordenante,
                    BankDeposit.rfc_ordenante,
                    CatMonedaSat.short_name.label("cat_moneda_sat_name"),
                    Company.society.label("company_name"),
                    CatBankingInstitution.short_name.label(
                        "cat_banking_institution_name"
                    ),
                    Subsidiaries.name.label("sucursal"),
                    Subsidiaries.subsidiary_id,
                )
                .join(Company, BankDeposit.company_id == Company.company_id)
                .join(
                    CatMonedaSat,
                    BankDeposit.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id,
                )
                .join(
                    CatBankingInstitution,
                    BankDeposit.cat_banking_institution_id
                    == CatBankingInstitution.cat_banking_institution_id,
                )
                .join(
                    Subsidiaries,
                    BankDeposit.subsidiary_id == Subsidiaries.subsidiary_id,
                )
                .filter(
                    BankDeposit.object_status_id.in_(
                        [
                            NO_ASOCIADO_object_status_id,
                            TOTALMENTE_TRANSFERIDO_object_status_id,
                            PARCIALMENTE_TRANSFERIDO_object_status_id,
                            SIN_APLICAR_object_status_id,
                            DEPURADO_object_status_id,
                        ]
                    )
                )
                .order_by(Subsidiaries.name.asc())
            )
            allPayments = self.session_manager.session.exec(query).all()

            allNewPayments = []

            for payment in allPayments:
                payment_dict = payment._asdict()
                if payment.object_status_id == NO_ASOCIADO_object_status_id:
                    payment_dict["payment_status"] = "NO ASOCIADO"
                    allNewPayments.append(payment_dict)
                elif (
                    payment.object_status_id == TOTALMENTE_TRANSFERIDO_object_status_id
                ):
                    payment_dict["payment_status"] = "TOTALMENTE TRANSFERIDO"
                    allNewPayments.append(payment_dict)
                elif (
                    payment.object_status_id
                    == PARCIALMENTE_TRANSFERIDO_object_status_id
                ):
                    payment_dict["payment_status"] = "PARCIALMENTE TRANSFERIDO"
                    allNewPayments.append(payment_dict)
                elif payment.object_status_id == SIN_APLICAR_object_status_id:
                    payment_dict["payment_status"] = "SIN APLICAR"
                    allNewPayments.append(payment_dict)
                elif payment.object_status_id == DEPURADO_object_status_id:
                    payment_dict["payment_status"] = "DEPURADO"
                    allNewPayments.append(payment_dict)
            return allNewPayments

        except Exception as e:
            self.logger.error(f"Error at get_all_payments: {str(e)}")
            return {"error": str(e)}

    def get_list_subsidiaries_names(self, args, kwargs) -> List[str]:
        try:
            # query = (
            #     select(
            #         Subsidiaries.name.label("subsidiary_name"),
            #         Subsidiaries.subsidiary_id,
            #         SubsidiaryCompanies.society
            #     ).join(
            #         SubsidiaryCompanies, Subsidiaries.subsidiary_id == SubsidiaryCompanies.subsidiary_id
            #     ).order_by(Subsidiaries.name.asc())
            # )
            query = select(
                Subsidiaries.name.label("subsidiary_name"),
                Subsidiaries.subsidiary_id,
            ).order_by(Subsidiaries.name.asc())
            allSubsidiaries = self.session_manager.session.exec(query).all()
            return allSubsidiaries
        except Exception as e:
            self.logger.error(f"\nError at get_list_subsidiaries_names: {str(e)}\n")
            return {"error": str(e)}

    def payment_transfer(self, payments_to_update, kwargs):
        try:
            (
                DEPURADO_object_status_id,
                NO_ASOCIADO_object_status_id,
                TOTALMENTE_TRANSFERIDO_object_status_id,
                PARCIALMENTE_TRANSFERIDO_object_status_id,
                SIN_APLICAR_object_status_id,
                *_,
            ) = self.get_object_status_ids()

            origin_payment_object_status_id = TOTALMENTE_TRANSFERIDO_object_status_id

            new_payment_object_status_id = NO_ASOCIADO_object_status_id

            payment_data = []
            bankDepositOut = []

            for payment in payments_to_update:
                if self.is_valid_bank_deposit(payment) != True:
                    return self.is_valid_bank_deposit(payment)
                payment_id = payment["id"]
                if payment_id:
                    foundPayment = (
                        self.session_manager.session.query(BankDeposit)
                        .filter(BankDeposit.bank_deposit_id == payment_id)
                        .one_or_none()
                    )
                    if foundPayment:
                        setattr(foundPayment, "updated_at", pendulum.now(TZ))
                        setattr(foundPayment, "updated_by", kwargs.get("email", ""))
                        setattr(
                            foundPayment,
                            "object_status_id",
                            origin_payment_object_status_id,
                        )
                        bankDepositOut.append(
                            {
                                "bank_deposit_id": payment_id,
                                "object_status_id": origin_payment_object_status_id,
                            }
                        )
                        self.session_manager.session.add(foundPayment)

                        new_payment_company_id = (
                            self.session_manager.session.query(
                                SubsidiaryCompanies.company_id
                            )
                            .filter(
                                SubsidiaryCompanies.subsidiary_id
                                == payment["sucursal_destino"]
                            )
                            .first()
                        )
                        if new_payment_company_id is None:
                            return {
                                "error": f"Company ID for subsidiary {payment['sucursal_destino']} not found"
                            }
                        new_payment_company_id = new_payment_company_id[0]

                        new_payment = {
                            "bank_deposit_id": uuid7(),
                            "bank_account": payment.get("bank_account", None),
                            "bank_deposit_date": payment.get("bank_deposit_date", None),
                            "bank_link": payment.get("bank_link", None),
                            "cat_banking_institution_id": payment.get(
                                "cat_banking_institution_id", None
                            ),
                            "cat_banking_institution_name": payment.get(
                                "cat_banking_institution_name", None
                            ),
                            "cat_formapago_sat_id": payment.get(
                                "cat_formapago_sat_id", None
                            ),
                            "cat_moneda_sat_id": payment.get("cat_moneda_sat_id", None),
                            "cat_moneda_sat_name": payment.get(
                                "cat_moneda_sat_name", None
                            ),
                            "cat_tax_id": payment.get("cat_tax_id"),
                            "cat_concept_payment_id": payment.get(
                                "cat_concept_payment_id"
                            ),
                            "company_id": new_payment_company_id,
                            "customer_id": payment.get("customer_id", None),
                            "concept": payment.get("concept", None),
                            "customers_reference_key": payment.get(
                                "customers_reference_key", None
                            ),
                            "exchange_type": payment.get("exchange_type", "0"),
                            "object_status_id": new_payment_object_status_id,
                            "reference_bankfeed": payment.get(
                                "reference_bankfeed", None
                            ),
                            "serial_number": payment.get("serial_number", None),
                            "subsidiary_id": payment.get("sucursal_destino", None),
                            "total_amount": payment.get("total_amount", "0"),
                            "banco_emisor": payment.get("banco_emisor", None),
                            "banco_ordenante": payment.get("banco_ordenante", None),
                            "banco_receptor": payment.get("banco_receptor", None),
                            "operation_number": payment.get("operation_number", None),
                            "rfc_emisor": payment.get("rfc_emisor", None),
                            "rfc_ordenante": payment.get("rfc_ordenante", None),
                            "rfc_receptor": payment.get("rfc_receptor", None),
                            "date_association": (
                                pendulum.now(TZ) if payment.get("customer_id") else None
                            ),
                            "created_by": kwargs.get("email", ""),
                            "created_at": pendulum.now(TZ),
                            "company_id_origin": foundPayment.company_id,
                            "subsidiary_id_origin": foundPayment.subsidiary_id,
                            "bank_deposit_id_origin": foundPayment.bank_deposit_id,
                        }
                        # self.session_manager.session.add(new_payment)

                        payment_data.append(new_payment)

                    else:
                        return {"error": f"Paymment with {payment_id} not found"}
                else:
                    return {"error": "Payment Id not provided"}

                self.session_manager.session.commit()

            logger.info("Bank_deposit updated correctly and set array payment")

            return payment_data, {"bank_deposit": bankDepositOut}
        except Exception as e:
            self.logger.error(f"\nError at update_payments: {str(e)}\n")
            return {"error": str(e)}

    def split_payment(self, payments, kwargs):
        try:
            with self.session_manager.session.begin():
                (
                    DEPURADO_object_status_id,
                    NO_ASOCIADO_object_status_id,
                    TOTALMENTE_TRANSFERIDO_object_status_id,
                    PARCIALMENTE_TRANSFERIDO_object_status_id,
                    SIN_APLICAR_object_status_id,
                    *_,
                ) = self.get_object_status_ids()

                origin_payment_object_status_id = (
                    TOTALMENTE_TRANSFERIDO_object_status_id
                )

                new_payment_object_status_id = NO_ASOCIADO_object_status_id

                origin_payment, *new_payments = payments

                if new_payments is None:
                    return {"error": "Theres only the original payment"}

                original_origin_payment = (
                    self.session_manager.session.query(BankDeposit)
                    .filter(BankDeposit.bank_deposit_id == origin_payment["id"])
                    .first()
                )

                original_payment = (
                    self.session_manager.session.query(Payment)
                    .filter(Payment.bank_deposit_id == origin_payment["id"])
                    .first()
                )

                if original_origin_payment is None:
                    return {"error": "Payment data not found"}

                original_origin_payment.object_status_id = (
                    origin_payment_object_status_id
                )
                original_origin_payment.updated_at = pendulum.now(TZ)
                original_origin_payment.updated_by = kwargs.get("email", "")
                bank_deposit_date = origin_payment.get("bank_deposit_date", None)

                origin_total_amount = origin_payment.get("total_amount") or 0

                payment_data = []

                if round(origin_total_amount, 2) > 0:
                    new_origin_payment = {
                        "bank_deposit_id": uuid7(),
                        "bank_account": origin_payment.get("bank_account", None),
                        "bank_deposit_date": bank_deposit_date,
                        "bank_link": origin_payment.get("bank_link", None),
                        "cat_banking_institution_id": origin_payment.get(
                            "cat_banking_institution_id", None
                        ),
                        "cat_banking_institution_name": origin_payment.get(
                            "cat_banking_institution_name", None
                        ),
                        "cat_formapago_sat_id": origin_payment.get(
                            "cat_formapago_sat_id", None
                        ),
                        "cat_moneda_sat_id": origin_payment.get(
                            "cat_moneda_sat_id", None
                        ),
                        "cat_moneda_sat_name": origin_payment.get(
                            "cat_moneda_sat_name", None
                        ),
                        "company_id": origin_payment.get("company_id", None),
                        "concept": origin_payment.get("concept", None),
                        "customer_id": origin_payment.get("customer_id", None),
                        "customers_reference_key": origin_payment.get(
                            "customers_reference_key", None
                        ),
                        "exchange_type": origin_payment.get("exchange_type", 0),
                        "object_status_id": new_payment_object_status_id,
                        "reference_bankfeed": origin_payment.get(
                            "reference_bankfeed", None
                        ),
                        "serial_number": origin_payment.get("serial_number", None),
                        "subsidiary_id": origin_payment.get("subsidiary_id", None),
                        "sucursal": origin_payment.get("sucursal", None),
                        "created_at": pendulum.now(TZ),
                        "created_by": kwargs.get("email", ""),
                        "updated_at": pendulum.now(TZ),
                        "updated_by": kwargs.get("email", ""),
                        "total_amount": origin_total_amount,
                        "company_id_origin": original_origin_payment.company_id,
                        "subsidiary_id_origin": original_origin_payment.subsidiary_id,
                        "bank_deposit_id_origin": original_origin_payment.bank_deposit_id,
                    }

                    # self.session_manager.session.add(new_origin_payment)

                    payment_data.append(new_origin_payment)

                for payment in new_payments:
                    if self.is_valid_bank_deposit(payment) != True:
                        return self.is_valid_bank_deposit(payment)
                    new_payment_company_id = (
                        self.session_manager.session.query(
                            SubsidiaryCompanies.company_id
                        )
                        .filter(
                            SubsidiaryCompanies.subsidiary_id
                            == payment["subsidiary_id"]
                        )
                        .first()
                    )
                    if new_payment_company_id is None:
                        return {
                            "error": f"Company ID not found for subsidiary_id {payment['subsidiary_id']}"
                        }
                    new_payment_company_id = new_payment_company_id[0]

                    new_payment = {
                        "bank_deposit_id": uuid7(),
                        "bank_account": payment.get("bank_account"),
                        "bank_deposit_date": bank_deposit_date,
                        "bank_link": payment.get("bank_link"),
                        "cat_banking_institution_id": payment.get(
                            "cat_banking_institution_id"
                        ),
                        "cat_banking_institution_name": payment.get(
                            "cat_banking_institution_name"
                        ),
                        "cat_formapago_sat_id": payment.get("cat_formapago_sat_id"),
                        "cat_moneda_sat_id": payment.get("cat_moneda_sat_id"),
                        "cat_moneda_sat_name": payment.get("cat_moneda_sat_name"),
                        "cat_tax_id": payment.get("cat_tax_id"),
                        "cat_concept_payment_id": payment.get("cat_concept_payment_id"),
                        "company_id": new_payment_company_id,
                        "concept": payment.get("concept"),
                        "customer_id": payment.get("customer_id"),
                        "customers_reference_key": payment.get(
                            "customers_reference_key"
                        ),
                        "exchange_type": payment.get("exchange_type", 0),
                        "object_status_id": new_payment_object_status_id,
                        "reference_bankfeed": payment.get("reference_bankfeed"),
                        "serial_number": payment.get("serial_number"),
                        "subsidiary_id": payment.get("subsidiary_id"),
                        "sucursal": payment.get("sucursal"),
                        "total_amount": payment.get("total_amount", 0),
                        "created_at": pendulum.now(TZ),
                        "created_by": kwargs.get("email", ""),
                        "date_association": (
                            pendulum.now(TZ) if payment.get("customer_id") else None
                        ),
                        "company_id_origin": original_origin_payment.company_id,
                        "subsidiary_id_origin": original_origin_payment.subsidiary_id,
                        "bank_deposit_id_origin": original_origin_payment.bank_deposit_id,
                    }
                    # self.session_manager.session.add(BankDeposit(**new_payment))

                    payment_data.append(new_payment)

                self.session_manager.session.add(original_origin_payment)

                if original_payment is not None:
                    original_payment.object_status_id = (
                        PagosCopan.TOTALMENTE_TRANSFERIDO.value
                    )
                    original_payment.updated_at = pendulum.now(TZ)
                    original_payment.updated_by = kwargs.get("email", "")

                    self.session_manager.session.add(original_payment)

                logger.info("Bank_deposit updated correctly and set array payment")

            return payment_data

        except Exception as e:
            self.logger.error(f"\nError at split_payment: {str(e)}\n")
            return {"error": str(e)}

    def get_associated_payments(self, id, kwargs):
        try:
            query = (
                self.session_manager.session.query(
                    BankDeposit.bank_deposit_id.label("id"),
                    BankDeposit.bankfeed_payment_id,
                    BankDeposit.cat_banking_institution_id,
                    BankDeposit.customer_id,
                    BankDeposit.company_id,
                    BankDeposit.concept,
                    BankDeposit.bank_account,
                    BankDeposit.bank_link,
                    BankDeposit.bank_deposit_date,
                    BankDeposit.serial_number,
                    BankDeposit.cat_formapago_sat_id,
                    BankDeposit.total_amount,
                    BankDeposit.cat_moneda_sat_id,
                    BankDeposit.reference_bankfeed,
                    BankDeposit.exchange_type,
                    BankDeposit.customers_reference_key,
                    BankDeposit.object_status_id,
                    BankDeposit.operation_number,
                    BankDeposit.banco_emisor,
                    BankDeposit.rfc_emisor,
                    BankDeposit.banco_receptor,
                    BankDeposit.rfc_receptor,
                    BankDeposit.banco_ordenante,
                    BankDeposit.rfc_ordenante,
                    BankDeposit.company_id_origin,
                    BankDeposit.subsidiary_id_origin,
                    BankDeposit.bank_deposit_id_origin,
                    CatMonedaSat.short_name.label("cat_moneda_sat_name"),
                    Company.society.label("company_name"),
                    CatBankingInstitution.short_name.label(
                        "cat_banking_institution_name"
                    ),
                    Subsidiaries.name.label("subsidiary_name"),
                    Subsidiaries.subsidiary_id,
                    Payment.object_status_id.label("payment_object_status_id"),
                    Payment.cat_tax_id,
                    Payment.cat_concept_payment_id,
                    CatStatus.name.label("payment_status"),
                    PaymentInvoice.payment_invoice_id.label("payment_applied"),
                )
                .join(Company, BankDeposit.company_id == Company.company_id)
                .join(
                    CatMonedaSat,
                    BankDeposit.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id,
                )
                .join(
                    CatBankingInstitution,
                    BankDeposit.cat_banking_institution_id
                    == CatBankingInstitution.cat_banking_institution_id,
                )
                .join(
                    Subsidiaries,
                    BankDeposit.subsidiary_id == Subsidiaries.subsidiary_id,
                )
                .join(
                    Payment,
                    BankDeposit.bank_deposit_id == Payment.bank_deposit_id,
                    isouter=True,
                )
                .join(
                    ObjectStatus,
                    ObjectStatus.object_status_id == Payment.object_status_id,
                )
                .join(CatStatus, ObjectStatus.cat_status_id == CatStatus.cat_status_id)
                .join(
                    PaymentInvoice,
                    PaymentInvoice.payment_id == Payment.payment_id,
                    isouter=True,
                )
                .filter(BankDeposit.bank_deposit_id_origin == id)
            )
            all_associated_payments = query.all()
            return all_associated_payments

        except Exception as e:
            self.logger.error(f"\nError at get_associated_payments: {str(e)}\n")
            return {"error": str(e)}

    def edit_payment(self, payments, kwargs):
        try:
            paymentsOut = []
            bankDepositOut = []
            email = kwargs.get("email", "")
            new_origin_payment, *new_payments = payments

            new_total_amount = new_origin_payment.get("total_amount", 0)

            totally_transfered_payment = (
                self.session_manager.session.query(BankDeposit)
                .filter(BankDeposit.bank_deposit_id == new_origin_payment.get("id"))
                .first()
            )

            if totally_transfered_payment is None:
                return {"error": "BankDeposit not found"}

            original_origin_payment = (
                self.session_manager.session.query(BankDeposit)
                .filter(
                    and_(
                        BankDeposit.bank_deposit_id_origin
                        == new_origin_payment.get("id"),
                        BankDeposit.subsidiary_id == BankDeposit.subsidiary_id_origin,
                    )
                )
                .first()
            )

            new_bank_deposit = None

            deposit_id = ''
            payment_related = None
            if original_origin_payment:
                deposit_id = original_origin_payment.bank_deposit_id
                payment_related = (
                    self.session_manager.session.query(Payment)
                    .filter(Payment.bank_deposit_id == deposit_id)
                    .one_or_none()
                )
            if new_total_amount == totally_transfered_payment.total_amount:
                logger.info(
                    f"request_id: {kwargs.get('request_id')} - Deleting bank_deposit copy origin with UUID: {deposit_id}"
                )
                sin_aplicar = PagosCopan.SIN_APLICAR.value
                bankDepositOut.append(
                    {"bank_deposit_id": deposit_id, "total_amount": "0"}
                )
                bankDepositOut.append(
                    {
                        "bank_deposit_id": new_origin_payment.get("id"),
                        "object_status_id": sin_aplicar,
                    }
                )
                totally_transfered_payment.object_status_id = sin_aplicar
                totally_transfered_payment.updated_at = pendulum.now(TZ)
                totally_transfered_payment.updated_by = email
                self.session_manager.session.add(totally_transfered_payment)
                if payment_related:
                    self.session_manager.session.delete(original_origin_payment)
                    paymentsOut.append(
                        {"payment_id": payment_related.payment_id, "total_amount": "0"}
                    )
                    self.session_manager.session.delete(payment_related)
            elif new_total_amount > 0 and original_origin_payment is None:
                new_bank_deposit = totally_transfered_payment.dict()

                new_bank_deposit["bank_deposit_id"] = uuid7()
                new_bank_deposit["total_amount"] = new_total_amount
                new_bank_deposit["company_id_origin"] = new_bank_deposit.get(
                    "company_id"
                )
                new_bank_deposit["subsidiary_id_origin"] = new_bank_deposit.get(
                    "subsidiary_id"
                )
                new_bank_deposit["bank_deposit_id_origin"] = new_origin_payment.get(
                    "id"
                )

            elif original_origin_payment is not None:
                if new_total_amount == 0:
                    logger.info(
                        f"request_id: {kwargs.get('request_id')} - Deleting bank_deposit copy origin with UUID: {deposit_id}"
                    )
                    bankDepositOut.append(
                        {"bank_deposit_id": deposit_id, "total_amount": "0"}
                    )
                    self.session_manager.session.delete(original_origin_payment)
                    if payment_related:
                        paymentsOut.append(
                            {
                                "payment_id": payment_related.payment_id,
                                "total_amount": "0",
                            }
                        )
                        self.session_manager.session.delete(payment_related)
                elif (
                    new_total_amount != original_origin_payment.total_amount.normalize()
                ):
                    new_state = PagosCopan.NO_ASOCIADO.value
                    original_origin_payment.total_amount = new_total_amount
                    original_origin_payment.updated_at = pendulum.now(TZ)
                    original_origin_payment.updated_by = email
                    original_origin_payment.object_status_id = new_state
                    bankDepositOut.append(
                        {
                            "bank_deposit_id": deposit_id,
                            "total_amount": str(new_total_amount),
                            "object_status_id": new_state,
                        }
                    )
                    self.session_manager.session.add(original_origin_payment)

                    if payment_related is not None:
                        payment_related.total_amount = new_total_amount
                        payment_related.subtotal_amount = new_total_amount
                        payment_related.balance = new_total_amount
                        payment_related.updated_at = pendulum.now(TZ)
                        payment_related.updated_by = email
                        payment_related.object_status_id = PagosCopan.CREADO.value
                        paymentsOut.append(
                            {
                                "payment_id": payment_related.payment_id,
                                "total_amount": str(new_total_amount),
                                "subtotal_amount": str(new_total_amount),
                                "object_status_id": PagosCopan.CREADO.value,
                            }
                        )
                        self.session_manager.session.add(payment_related)

            for payment in new_payments:
                payment_id = payment["id"]
                payment["total_amount"] = payment.get("total_amount", 0)
                foundBankDeposit = (
                    self.session_manager.session.query(BankDeposit)
                    .filter(BankDeposit.bank_deposit_id == payment_id)
                    .one_or_none()
                )
                foundPayment = (
                    self.session_manager.session.query(Payment)
                    .filter(Payment.bank_deposit_id == payment_id)
                    .one_or_none()
                )
                if payment.get("deleted", False):
                    logger.info(
                        f"request_id: {kwargs.get('request_id')} - Deleting bank_deposit with UUID: {payment_id}"
                    )
                    if foundBankDeposit:
                        bankDepositOut.append(
                            {"bank_deposit_id": payment_id, "total_amount": "0"}
                        )
                        self.session_manager.session.delete(foundBankDeposit)
                        if foundPayment:
                            paymentsOut.append(
                                {
                                    "payment_id": foundPayment.payment_id,
                                    "total_amount": "0",
                                }
                            )
                            self.session_manager.session.delete(foundPayment)
                    else:
                        return {"error": f"Paymment with {payment_id} not found"}
                    continue
                if payment_id:
                    if foundBankDeposit:
                        objectStatus = (
                            PagosCopan.ASOCIADO.value
                            if payment.get("customer_id", None)
                            else PagosCopan.NO_ASOCIADO.value
                        )
                        setattr(foundBankDeposit, "updated_at", pendulum.now(TZ))
                        setattr(foundBankDeposit, "updated_by", email)
                        setattr(foundBankDeposit, "object_status_id", objectStatus)
                        setattr(
                            foundBankDeposit,
                            "total_amount",
                            payment.get("total_amount"),
                        )
                        setattr(
                            foundBankDeposit,
                            "customer_id",
                            payment.get("customer_id", None),
                        )
                        setattr(
                            foundBankDeposit,
                            "cat_formapago_sat_id",
                            payment.get("cat_formapago_sat_id", None),
                        )
                        bankDepositOut.append(
                            {
                                "bank_deposit_id": payment_id,
                                "total_amount": str(payment.get("total_amount")),
                                "customer_id": payment.get("customer_id", ""),
                                "cat_formapago_sat_id": payment.get(
                                    "cat_formapago_sat_id", ""
                                ),
                                "object_status_id": objectStatus,
                            }
                        )
                        self.session_manager.session.add(foundBankDeposit)
                        if foundPayment:
                            setattr(foundPayment, "updated_at", pendulum.now(TZ))
                            setattr(foundPayment, "updated_by", email)
                            setattr(
                                foundPayment,
                                "total_amount",
                                payment.get("total_amount"),
                            )
                            setattr(
                                foundPayment, "balance", payment.get("total_amount")
                            )
                            setattr(
                                foundPayment,
                                "subtotal_amount",
                                payment.get("total_amount"),
                            )
                            setattr(
                                foundPayment,
                                "customer_id",
                                payment.get("customer_id", None),
                            )
                            setattr(
                                foundPayment,
                                "cat_tax_id",
                                payment.get("cat_tax_id", None),
                            )
                            setattr(
                                foundPayment,
                                "cat_formapago_sat_id",
                                payment.get("cat_formapago_sat_id", None),
                            )
                            setattr(
                                foundPayment,
                                "cat_concept_payment_id",
                                payment.get("cat_concept_payment_id", None),
                            )
                            paymentOut = {
                                "payment_id": foundPayment.payment_id,
                                "total_amount": str(payment.get("total_amount")),
                                "subtotal_amount": str(payment.get("total_amount", "")),
                                "customer_id": str(payment.get("customer_id", "")),
                                "cat_tax_id": str(payment.get("cat_tax_id", "")),
                                "cat_formapago_sat_id": str(
                                    payment.get("cat_formapago_sat_id", "")
                                ),
                                "cat_concept_payment_id": str(
                                    payment.get("cat_concept_payment_id", "")
                                ),
                            }
                            if payment.get("customer_id", None):
                                cat_tax_id = payment.get(
                                    "cat_tax_id", foundPayment.cat_tax_id
                                )
                                total = payment.get("total_amount")
                                if cat_tax_id:
                                    tax_repository = CatTaxesRepository(
                                        self.session_manager
                                    )
                                    tax = tax_repository.get_cat_taxes(cat_tax_id)
                                    _subtotal_amount = total / (
                                        1 + Decimal(tax.tax_number)
                                    )
                                    subtotal_amount = round(_subtotal_amount, 2)
                                    _tax_amount = total - subtotal_amount
                                    tax_amount = round(_tax_amount, 2)
                                    setattr(
                                        foundPayment, "subtotal_amount", subtotal_amount
                                    )
                                    setattr(foundPayment, "tax_amount", tax_amount)
                                    paymentOut["subtotal_amount"] = str(subtotal_amount)
                                    paymentOut["tax_amount"] = str(tax_amount)
                            paymentsOut.append(paymentOut)
                            self.session_manager.session.add(foundPayment)
                    else:
                        return {"error": f"Payment with {payment_id} not found"}
                else:
                    return {"error": "Payment ID not provided"}
            self.session_manager.session.commit()

            result_data = {
                "payment": paymentsOut,
                "bank_deposit": bankDepositOut,
            }

            logger.info(
                f"request_id: {kwargs.get('request_id')} - Finish update bank deposit in repository"
            )
            new_bank_deposit = [new_bank_deposit] if new_bank_deposit else None
            return result_data, new_bank_deposit
        except Exception as e:
            self.logger.error(f"\nError at edit_payment: {str(e)}\n")
            return {"error": str(e)}

    def debug_payment(self, payment_id, kwargs):
        try:
            with self.session_manager.session.begin():
                bankDepositOut = []

                if payment_id is None:
                    return {"error": "The payment id is missing"}

                found_payment = (
                    self.session_manager.session.query(BankDeposit)
                    .filter(BankDeposit.bank_deposit_id == payment_id)
                    .first()
                )

                if found_payment is None:
                    return {"error": f"BankDeposit not found with id: {payment_id}"}

                DEPURADO_object_status_id, *_ = self.get_object_status_ids()

                debugged_payment_object_status_id = DEPURADO_object_status_id

                found_payment.object_status_id = debugged_payment_object_status_id
                found_payment.updated_by = kwargs.get("email", "")
                found_payment.updated_at = pendulum.now(TZ)
                bankDepositOut.append(
                    {
                        "bank_deposit_id": payment_id,
                        "object_status_id": DEPURADO_object_status_id,
                    }
                )
                self.session_manager.session.add(found_payment)

            return {"bank_deposit": bankDepositOut}

        except Exception as e:
            self.logger.error(f"\nError at split_payment: {str(e)}\n")
            return {"error": str(e)}


class PaymentRepository:
    def create_table(self, table_name):
        return Table(
            table_name,
            self.metadata,
            autoload_with=self.session.bind,
            schema=SCHEMA_BILLING,
        )

    def __init__(self, session) -> None:
        self.session = session
        self.metadata = MetaData()

    def payment_add(self, payment: Payment):
        self.session.add(payment)

    def link_customer(self, _filterupdate: dict):

        query = select(Payment).where(Payment.payment_id == _filterupdate["payment_id"])
        payment = self.session.exec(query).one()

        payment.customer_id = None
        payment.subtotal_amount = None
        payment.cat_tax_id = None
        payment.tax_amount = None
        payment.financial_expense = None

        if _filterupdate["associate"] == 1:
            payment.customer_id = _filterupdate["customer_id"]
            payment.subtotal_amount = _filterupdate["subtotal_amount"]
            payment.cat_tax_id = _filterupdate["tax_id"]
            payment.tax_amount = _filterupdate["tax_amount"]
            payment.financial_expense = _filterupdate["financial_expense"]

        self.session.add(payment)
        self.session.commit()

    def bulk_insert_partials(self, data):
        self.session.bulk_insert_mappings(Payment, data)

    def update_payment(self, payment_data):
        self.session.add(payment_data)

    def exist_payment_invoice_relationship(self, payment_id):
        query = select(PaymentInvoice).where(PaymentInvoice.payment_id == payment_id)
        result = self.session.exec(query).all()

        return len(result) > 0

    def update_payment_object_status(self, updates):
        for payment_id, update_data in updates.items():
            query = select(Payment).where(Payment.payment_id == payment_id)
            payment = self.session.exec(query).one_or_none()

            if payment:
                for field, value in update_data.items():
                    setattr(payment, field, value)
                payment.updated_at = pendulum.now(TZ)
                self.session.add(payment)
            else:
                print(f"Warning: Payment with ID {payment_id} not found.")

        self.session.commit()

    def get_payment_list(self, filter_billing, cursor_id=None, limit=100):
        payment_table = Payment

        customers_table = self.create_table("customers")
        cat_banking_institution_table = self.create_table("cat_banking_institutions")
        subsidiaries_table = self.create_table("subsidiaries")
        companies_table = self.create_table("companies")

        strategies = [
            CombinedStatusJoinStrategy(),
            CatTaxesStrategy(),
            CatMonedaSATStrategy(),
            CatFormaPagoSATStrategy(),
        ]

        query_builder = configure_query(None, strategies, payment_table)

        query_builder.add_join(
            customers_table,
            payment_table.customer_id == customers_table.c.customer_id,
            is_outer=True,
        )

        query_builder.add_join(
            cat_banking_institution_table,
            payment_table.cat_banking_institution_id
            == cat_banking_institution_table.c.cat_banking_institution_id,
            is_outer=True,
        )
        query_builder.add_join(
            subsidiaries_table,
            payment_table.subsidiary_id == subsidiaries_table.c.subsidiary_id,
            is_outer=True,
        )
        query_builder.add_join(
            companies_table,
            payment_table.company_id == companies_table.c.company_id,
            is_outer=True,
        )

        query_builder.add_join(
            ConceptPayment,
            payment_table.cat_concept_payment_id
            == ConceptPayment.cat_concept_payment_id,
            is_outer=True,
        )

        query_builder.add_join(
            CustomersIntegration,
            payment_table.customer_integration_id
            == CustomersIntegration.customer_integration_id,
            is_outer=True,
        )

        if filter_billing.date_init or filter_billing.date_end:
            query_builder.add_date_range_condition(
                payment_table.payment_date,
                filter_billing.date_init,
                filter_billing.date_end,
            )

        if filter_billing.reference_bankfeed != None:
            query_builder.add_condition(
                payment_table.reference_bankfeed.like(
                    f"%{filter_billing.reference_bankfeed}%"
                )
            )

        query_builder.add_select_columns(
            Payment.payment_id,
            Payment.customer_id,
            func.coalesce(CustomersIntegration.name, customers_table.c.name).label(
                "customer_name"
            ),
            func.coalesce(
                CustomersIntegration.short_name, customers_table.c.short_name
            ).label("short_name"),
            Payment.subsidiary_id,
            subsidiaries_table.c.name.label("subsidiary_name"),
            Payment.company_id,
            companies_table.c.name.label("company_name"),
            Payment.payment_date,
            Payment.total_amount,
            Payment.subtotal_amount,
            Payment.cat_tax_id,
            CatTaxes.name.label("cat_tax_name"),
            Payment.tax_amount,
            Payment.financial_expense,
            Payment.serial_number,
            Payment.description,
            Payment.bank_account,
            Payment.bank_link,
            Payment.bank_deposit_id,
            Payment.cat_formapago_sat_id,
            CatFormaPagoSat.long_name.label("cat_formapago_sat_name"),
            Payment.cat_banking_institution_id,
            cat_banking_institution_table.c.name.label("cat_banking_institution_name"),
            Payment.cat_moneda_sat_id,
            CatMonedaSat.c_moneda.label("cat_moneda_sat_name"),
            Payment.customers_reference_key,
            Payment.reference_bankfeed,
            Payment.object_status_id,
            CatStatus.name.label("object_status_name"),
            Payment.cat_concept_payment_id,
            ConceptPayment.description.label("concept_payment_description"),
        )

        if filter_billing.customer_integration_ids != []:
            query_builder.add_condition(
                Payment.customer_integration_id.in_(
                    filter_billing.customer_integration_ids
                )
            )
        elif filter_billing.customers_ids != []:
            query_builder.add_condition(
                and_(
                    Payment.customer_id.in_(filter_billing.customers_ids),
                    Payment.customer_integration_id.is_(None),
                )
            )

        if filter_billing.company_ids != []:
            query_builder.add_condition(
                Payment.company_id.in_(filter_billing.company_ids)
            )

        ObjectsValidate = [
            Pagos.CREADO_COPAN.value,
            Pagos.SIN_APLICAR_COPAN.value,
            Pagos.TOTALMENTE_APLICADO_COPAN.value,
            Pagos.PARCIALMENTE_APLICADO_COPAN.value,
        ]

        if filter_billing.status:
            ObjectsValidate = [
                Pagos.TOTALMENTE_APLICADO_COPAN.value,
                Pagos.PARCIALMENTE_APLICADO_COPAN.value,
            ]

        query_builder = query_builder.add_condition(
            Payment.object_status_id.in_(ObjectsValidate)
        )

        pagination_info = paginate(
            query_builder, self.session, payment_table, cursor_id, limit
        )
        return pagination_info

    def get_payment_id(self, id: str):
        query = select(Payment).where(Payment.payment_id == id)
        return self.session.exec(query).one_or_none()

    def get_validate_bank_deposit(self, payment_id):
        query = select(Payment.bank_deposit_id).where(Payment.payment_id == payment_id)
        return self.session.exec(query).one_or_none()

    def get_payment_application_list(self, filters_payment):

        ObjectsValidate = [
            Pagos.TOTALMENTE_APLICADO_COPAN.value,
            Pagos.PARCIALMENTE_APLICADO_COPAN.value,
        ]

        query = (
            select(
                Payment.payment_id,
                Payment.customer_id,
                func.coalesce(CustomersIntegration.name, Customers.name).label(
                    "customer_name"
                ),
                func.coalesce(
                    CustomersIntegration.short_name, Customers.short_name
                ).label("short_name"),
                Payment.subsidiary_id,
                Subsidiaries.name.label("subsidiary_name"),
                Payment.company_id,
                Company.name.label("company_name"),
                Payment.payment_date,
                Payment.total_amount,
                Payment.subtotal_amount,
                Payment.cat_tax_id,
                CatTaxes.name.label("cat_tax_name"),
                Payment.tax_amount,
                Payment.financial_expense,
                Payment.serial_number,
                Payment.description,
                Payment.bank_account,
                Payment.bank_link,
                Payment.cat_formapago_sat_id,
                CatFormaPagoSat.long_name.label("cat_formapago_sat_name"),
                Payment.cat_banking_institution_id,
                CatBankingInstitution.name.label("cat_banking_institution_name"),
                Payment.cat_moneda_sat_id,
                CatMonedaSat.c_moneda.label("cat_moneda_sat_name"),
                Payment.customers_reference_key,
                Payment.reference_bankfeed,
                Payment.object_status_id,
                CatStatus.name.label("object_status_name"),
                Payment.cat_concept_payment_id,
                ConceptPayment.description.label("concept_payment_description"),
            )
            .distinct()
            .join(PaymentInvoice, PaymentInvoice.payment_id == Payment.payment_id)
            .join(Customers, Customers.customer_id == Payment.customer_id)
            .join(
                CustomersIntegration,
                CustomersIntegration.customer_integration_id
                == Payment.customer_integration_id,
                isouter=True,
            )
            .join(Subsidiaries, Subsidiaries.subsidiary_id == Payment.subsidiary_id)
            .join(Company, Company.company_id == Payment.company_id)
            .join(CatTaxes, CatTaxes.cat_tax_id == Payment.cat_tax_id)
            .join(
                CatFormaPagoSat,
                CatFormaPagoSat.cat_formapago_sat_id == Payment.cat_formapago_sat_id,
            )
            .join(
                CatBankingInstitution,
                CatBankingInstitution.cat_banking_institution_id
                == Payment.cat_banking_institution_id,
            )
            .join(
                CatMonedaSat,
                CatMonedaSat.cat_moneda_sat_id == Payment.cat_moneda_sat_id,
            )
            .join(
                ObjectStatus, ObjectStatus.object_status_id == Payment.object_status_id
            )
            .join(CatStatus, CatStatus.cat_status_id == ObjectStatus.cat_status_id)
            .join(
                ConceptPayment,
                ConceptPayment.cat_concept_payment_id == Payment.cat_concept_payment_id,
                isouter=True,
            )
        )

        query = query.where(
            and_(
                Payment.subsidiary_id == filters_payment.subsidiary_id,
                Payment.object_status_id.in_(ObjectsValidate),
            )
        )

        if filters_payment.company_ids != []:
            query = query.where(Payment.company_id.in_(filters_payment.company_ids))

        if filters_payment.reference_bankfeed:
            query = query.where(
                Payment.reference_bankfeed.like(
                    f"%{filters_payment.reference_bankfeed}%"
                )
            )

        if filters_payment.date_init and filters_payment.date_end:
            init, end = formattedStartEndDate(
                filters_payment.date_init,
                filters_payment.date_end,
            )
            query = query.where(
                PaymentInvoice.payment_invoice_relation_date.between(init, end)
            )
        elif filters_payment.date_init:
            init, _ = formattedStartEndDate(filters_payment.date_init, None)
            query = query.where(PaymentInvoice.payment_invoice_relation_date >= init)
        elif filters_payment.date_end:
            _, end = formattedStartEndDate(None, filters_payment.date_end)
            query = query.where(PaymentInvoice.payment_invoice_relation_date <= end)

        if filters_payment.customer_integration_ids != []:
            query = query.where(
                Payment.customer_integration_id.in_(
                    filters_payment.customer_integration_ids
                )
            )

        if filters_payment.customers_ids != []:
            query = query.where(
                and_(Payment.customer_id.in_(filters_payment.customers_ids)),
                Payment.customer_integration_id.is_(None),
            )

        if (
            filters_payment.folio_interface_init
            or filters_payment.folio_interface_end
            or filters_payment.folio_invoice_init
            or filters_payment.folio_invoice_end
            or filters_payment.uuid_postmark
        ):
            query = (
                query.join(Invoice, Invoice.invoice_id == PaymentInvoice.invoice_id)
                .join(InvoiceFixData, InvoiceFixData.invoice_id == Invoice.invoice_id)
                .join(
                    ElectronicPostmark, ElectronicPostmark.cfdi_id == Invoice.invoice_id
                )
                .distinct()
            )

            # folio_interface_init, folio_interface_end
            # Se ocupan como Fechas
            if (
                filters_payment.folio_interface_init
                and filters_payment.folio_interface_end
            ):
                init, end = formattedStartEndDate(
                    filters_payment.folio_interface_init,
                    filters_payment.folio_interface_end,
                )
                query = query.where(Invoice.date_invoice.between(init, end))

            elif filters_payment.folio_interface_init:
                init, _ = formattedStartEndDate(
                    filters_payment.folio_interface_init, None
                )
                query = query.where(Invoice.date_invoice >= init)

            elif filters_payment.folio_interface_end:
                _, end = formattedStartEndDate(
                    None, filters_payment.folio_interface_end
                )
                query = query.where(Invoice.date_invoice <= end)

            if filters_payment.folio_invoice_init and filters_payment.folio_invoice_end:
                query = query.where(
                    Invoice.folio.between(
                        int(filters_payment.folio_invoice_init),
                        int(filters_payment.folio_invoice_end),
                    )
                )
            elif filters_payment.folio_invoice_init:
                query = query.where(
                    Invoice.folio >= int(filters_payment.folio_invoice_init)
                )

            elif filters_payment.folio_invoice_end:
                query = query.where(
                    Invoice.folio <= int(filters_payment.folio_invoice_end)
                )

            if filters_payment.uuid_postmark:
                query = query.where(
                    ElectronicPostmark.cfdi_id == filters_payment.uuid_postmark
                )

        pagination = PaginationTest(
            session=self.session,
            query=query,
            page=int(filters_payment.page if filters_payment.page else 1),
            per_page=int(
                filters_payment.max_rows if filters_payment.max_rows else MAX_ROWS
            ),
        )

        payments_rows = [payments._asdict() for payments in pagination.items]

        return {
            "total_records": pagination.total_records,
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total_pages": pagination.total_pages,
            "next_page": pagination.next_page,
            "prev_page": pagination.prev_page,
            "has_next": pagination.has_next,
            "has_prev": pagination.has_prev,
            "data": payments_rows,
        }

    def update_balance_column(self, payment_id: str, balance: Decimal):
        query = select(Payment).where(Payment.payment_id == payment_id)
        payment = self.session.exec(query).one()
        payment.balance = balance
        self.session.add(payment)
        self.session.flush()

    def update_external_payment_record(self, payment_id: str, data: dict):
        try:
            query = (
                update(Payment).where(Payment.payment_id == payment_id).values(**data)
            )
            payment = self.session.exec(query).one()
            self.session.add(payment)
            self.session.flush()
        except Exception as e:
            logger.error(f"Error at update_external_payment_record: {str(e)}")
            raise e

    def sync_external_payment(self, payment_id, data):
        query = (
            update(PaymentInvoice)
            .where(PaymentInvoice.payment_id == payment_id)
            .values(**data)
        )
        result = self.session.exec(query)

        return result


class PaymentBankDepositRepository:

    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def payment_bank_add(self, payment: PaymentBankDeposit):
        self.session_manager.session.add(payment)

    def payment_bank_delete(self, paymentId):
        query = select(PaymentBankDeposit).where(
            PaymentBankDeposit.payment_bank_deposit_id == paymentId
        )
        paymentBankDeposit = self.session_manager.session.exec(query).one()
        self.session_manager.session.delete(paymentBankDeposit)
        self.session_manager.session.commit()


class CatBankingInstitutionRepository:

    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def get_banking_institution_id(self, name: str):
        query = select(CatBankingInstitution).where(
            CatBankingInstitution.short_name == name
        )
        return self.session_manager.session.exec(query).one()


class CatTaxesRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def get_cat_taxes(self, id: str):
        query = select(CatTaxes).where(CatTaxes.cat_tax_id == id)
        return self.session_manager.session.exec(query).one()

    def get_by_number(self, tax_number):
        query = (
            select(CatTaxes.cat_tax_id)
            .join(
                CatTypeTax,
                and_(
                    CatTypeTax.cat_type_tax_id == CatTaxes.cat_type_tax_id,
                    CatTypeTax.name == "RETENIDO",
                ),
            )
            .where(CatTaxes.tax_number == tax_number)
        )

        return self.session_manager.exec(query).first()


class RelationshipPaymentInvoiceRepository:
    def __init__(self, session) -> None:
        self.session = session
        self.logger = logging.getLogger(__name__)

    def payment_invoice_delete(self, payment_invoice_id):

        query = select(PaymentInvoice).where(
            PaymentInvoice.payment_invoice_id == payment_invoice_id
        )
        payment_invoice = self.session.exec(query).one_or_none()

        if payment_invoice:
            self.session.delete(payment_invoice)

    def get_invoices_list(self, _filterpaymentinvoice: FilterPaymentInvoice):

        FILTER_STATUS_PAYMENTS_INVOICES = [
            Facturas.PAGADA_PARCIALMENTE.value,
            Facturas.PENDIENTE_DE_PAGO.value,
        ]

        init, end = formattedStartEndDate(
            _filterpaymentinvoice.date_init, _filterpaymentinvoice.date_end
        )
        date_invoice = ""
        if _filterpaymentinvoice.date_init and _filterpaymentinvoice.date_end:
            date_invoice = f"\"{SCHEMA_BILLING}\".invoices.date_invoice between '{init}'  and '{end}'"
        elif _filterpaymentinvoice.date_init:
            date_invoice = f"\"{SCHEMA_BILLING}\".invoices.date_invoice >= '{init}'"
        elif _filterpaymentinvoice.date_end:
            date_invoice = f"\"{SCHEMA_BILLING}\".invoices.date_invoice <= '{end}'"

        stmt_amount_related_invoice = (
            select(
                PaymentInvoice.invoice_id,
                func.coalesce(
                    func.sum(
                        (
                            text(
                                "(SELECT CASE WHEN cat_conversion_type.operation='*' THEN coalesce(payment_invoice.amount_total, 1) / coalesce(payment_invoice.exchange_rate, 1) WHEN cat_conversion_type.operation='/' THEN coalesce(payment_invoice.amount_total, 1) * coalesce(payment_invoice.exchange_rate, 1) ELSE payment_invoice.amount_total END)"
                            )
                        )
                    ),
                    0,
                ).label("amount_related"),
                func.coalesce(func.sum(PaymentInvoice.financial_expense), 0).label(
                    "financial_expense"
                ),
            )
            .select_from(PaymentInvoice)
            .join(
                Invoice,
                and_(
                    Invoice.invoice_id == PaymentInvoice.invoice_id, text(date_invoice)
                ),
            )
            .join(
                cat_conversion_type,
                PaymentInvoice.cat_conversion_type_id
                == cat_conversion_type.cat_conversion_type_id,
                isouter=True,
            )
            .group_by(PaymentInvoice.invoice_id)
            .subquery()
        )

        stmt_contract_invoice = (
            (
                select(
                    ContractInvoice.invoice_id.label("invoice_id"),
                    Contract.short_name.label("contract_name"),
                ).join(Contract, Contract.contract_id == ContractInvoice.contract_id)
            )
            .group_by(ContractInvoice.invoice_id, Contract.short_name)
            .subquery()
        )

        smt_amount_related_credit_notes = (
            select(
                CreditNoteInvoice.invoice_id,
                func.coalesce(func.sum(CreditNoteInvoice.total_related), 2).label(
                    "amount_credit_note"
                ),
            )
            .group_by(CreditNoteInvoice.invoice_id)
            .subquery()
        )

        stmt_invoices = (
            select(
                Invoice.invoice_id,
                InvoiceFixData.formatted_folio.label("folio"),
                Invoice.subtotal,
                Invoice.total,
                Invoice.observations,
                Invoice.exchange_rate,
                Invoice.customer_id,
                InvoiceFixData.customer_integration_id,
                func.coalesce(
                    CustomersIntegration.short_name, Customers.short_name
                ).label("short_name"),
                Invoice.object_status_id,
                Invoice.date_invoice.label("invoice_date"),
                CatMonedaSat.c_moneda.label("currency_symbol"),
                CatMonedaSat.short_name.label("currency_name"),
                CatMonedaSat.cat_moneda_sat_id.label("currency_id"),
                Company.company_id,
                Company.name.label("company_name"),
                CatTaxes.short_name.label("tax_short_name"),
                CatTaxes.cat_tax_id.label("tax_id"),
                (
                    func.coalesce(stmt_amount_related_invoice.c.amount_related, 0)
                    + func.coalesce(stmt_amount_related_invoice.c.financial_expense, 0)
                    + func.coalesce(
                        smt_amount_related_credit_notes.c.amount_credit_note, 0
                    )
                ).label("amount_related"),
                CatStatus.name.label("invoice_status"),
                func.coalesce(stmt_contract_invoice.c.contract_name, "S/C").label(
                    "contract_name"
                ),
            )
            .select_from(Invoice)
            .join(Company, Invoice.company_id == Company.company_id)
            .join(
                SubsidiaryCompanies,
                and_(
                    SubsidiaryCompanies.company_id == Company.company_id,
                    SubsidiaryCompanies.subsidiary_id == Invoice.subsidiary_id,
                ),
                isouter=True,
            )
            .join(
                CatTaxes, Invoice.iva_cat_taxes_id == CatTaxes.cat_tax_id, isouter=True
            )
            .join(
                ObjectStatus,
                Invoice.object_status_id == ObjectStatus.object_status_id,
                isouter=True,
            )
            .join(
                CatMonedaSat,
                Invoice.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id,
                isouter=True,
            )
            .join(
                stmt_amount_related_invoice,
                Invoice.invoice_id == stmt_amount_related_invoice.c.invoice_id,
                isouter=True,
            )
            .join(
                smt_amount_related_credit_notes,
                Invoice.invoice_id == smt_amount_related_credit_notes.c.invoice_id,
                isouter=True,
            )
            .join(
                stmt_contract_invoice,
                Invoice.invoice_id == stmt_contract_invoice.c.invoice_id,
                isouter=True,
            )
            .join(
                InvoiceFixData,
                Invoice.invoice_id == InvoiceFixData.invoice_id,
                isouter=True,
            )
            .join(Customers, Customers.customer_id == InvoiceFixData.customer_id)
            .join(
                CustomersIntegration,
                CustomersIntegration.customer_integration_id
                == InvoiceFixData.customer_integration_id,
                isouter=True,
            )
        )

        stmt_invoices = stmt_invoices.join(
            CatStatus, ObjectStatus.cat_status_id == CatStatus.cat_status_id
        )
        stmt_invoices = stmt_invoices.where(
            Invoice.object_status_id.in_(FILTER_STATUS_PAYMENTS_INVOICES)
        )

        if _filterpaymentinvoice.company_id != None:

            if _filterpaymentinvoice.society == SOCIETY_DEFAULT:
                stmt_invoices = stmt_invoices.where(
                    or_(
                        SubsidiaryCompanies.company_id
                        == _filterpaymentinvoice.company_id,
                        SubsidiaryCompanies.society == _filterpaymentinvoice.society,
                    )
                )
            else:
                stmt_invoices = stmt_invoices.where(
                    Invoice.company_id == _filterpaymentinvoice.company_id
                )

        if _filterpaymentinvoice.customer_integration_id:
            stmt_invoices = stmt_invoices.where(
                InvoiceFixData.customer_integration_id
                == _filterpaymentinvoice.customer_integration_id
            )
        elif _filterpaymentinvoice.customer_id:
            stmt_invoices = stmt_invoices.where(
                and_(
                    Invoice.customer_id == _filterpaymentinvoice.customer_id,
                    InvoiceFixData.customer_integration_id.is_(None),
                )
            )

        if (
            _filterpaymentinvoice.date_init != None
            and _filterpaymentinvoice.date_end != None
        ):

            starting, ending = self.formattedStartEndDate(
                _filterpaymentinvoice.date_init, _filterpaymentinvoice.date_end
            )

            stmt_invoices = stmt_invoices.filter(
                text("invoices.date_invoice between :starting  and :ending")
            ).params(starting=starting, ending=ending)

        if (
            _filterpaymentinvoice.date_init != None
            and _filterpaymentinvoice.date_end == None
        ):

            starting, _ = self.formattedStartEndDate(
                _filterpaymentinvoice.date_init, None
            )

            stmt_invoices = stmt_invoices.filter(
                text("invoices.date_invoice  >=:starting")
            ).params(starting=starting)

        elif (
            _filterpaymentinvoice.date_init == None
            and _filterpaymentinvoice.date_end != None
        ):

            _, ending = self.formattedStartEndDate(None, _filterpaymentinvoice.date_end)

            stmt_invoices = stmt_invoices.filter(
                text("invoices.date_invoice <=:ending")
            ).params(ending=ending)

        invoices_total_records = self.session.scalar(
            select(func.count()).select_from(stmt_invoices)
        )

        stmt_invoices = stmt_invoices.order_by(asc(Invoice.date_invoice))
        stmt_invoices = stmt_invoices.offset(_filterpaymentinvoice.offset).limit(
            _filterpaymentinvoice.limit
        )

        invoices = self.session.execute(stmt_invoices).all()

        return {"invoices": invoices, "invoices_total_records": invoices_total_records}

    def get_payments_list(self, _filterpaymentinvoice: FilterPaymentInvoice):

        FILTER_STATUS_PAYMENTS = [
            Pagos.CREADO_COPAN.value,
            Pagos.SIN_APLICAR_COPAN.value,
            Pagos.PARCIALMENTE_APLICADO_COPAN.value,
        ]

        stmt_amount_related_payment = (
            select(
                PaymentInvoice.payment_id,
                func.coalesce(func.sum(PaymentInvoice.amount_total), 0).label(
                    "amount_related"
                ),
                func.coalesce(func.sum(PaymentInvoice.financial_expense), 0).label(
                    "financial_expense_related"
                ),
            )
            .select_from(PaymentInvoice)
            .join(
                cat_conversion_type,
                PaymentInvoice.cat_conversion_type_id
                == cat_conversion_type.cat_conversion_type_id,
                isouter=True,
            )
            .group_by(PaymentInvoice.payment_id)
            .subquery()
        )

        stmt_payments = (
            select(
                Payment.payment_id,
                Payment.total_amount,
                Payment.subtotal_amount,
                func.coalesce(Payment.financial_expense, 0).label("financial_expense"),
                Payment.company_id,
                Payment.payment_date,
                Payment.customer_id,
                Payment.customer_integration_id,
                func.coalesce(
                    CustomersIntegration.short_name, Customers.short_name
                ).label("short_name"),
                Payment.object_status_id,
                Payment.reference_bankfeed,
                Payment.bank_account,
                Payment.financial_expense_apply,
                Payment.cat_formapago_sat_id,
                CatStatus.name,
                CatMonedaSat.c_moneda.label("currency_symbol"),
                CatMonedaSat.short_name.label("currency_name"),
                CatMonedaSat.name.label("type_currency"),
                CatMonedaSat.cat_moneda_sat_id.label("currency_id"),
                CatTaxes.short_name.label("tax_short_name"),
                CatTaxes.cat_tax_id.label("tax_id"),
                CatStatus.name.label("payment_status"),
                CatFormaPagoSat.name.label("payment_method"),
                func.coalesce(
                    (
                        stmt_amount_related_payment.c.amount_related
                        + stmt_amount_related_payment.c.financial_expense_related
                    ),
                    0,
                ).label("amount_related"),
                func.coalesce(Payment.retention, 0).label("retention"),
                Payment.cat_banking_institution_id,
                CatBankingInstitution.name.label("cat_banking_name"),
            )
            .select_from(Payment)
            .join(
                ObjectStatus,
                Payment.object_status_id == ObjectStatus.object_status_id,
                isouter=True,
            )
            .join(
                CatMonedaSat,
                Payment.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id,
                isouter=True,
            )
            .join(CatTaxes, Payment.cat_tax_id == CatTaxes.cat_tax_id, isouter=True)
            .join(
                stmt_amount_related_payment,
                Payment.payment_id == stmt_amount_related_payment.c.payment_id,
                isouter=True,
            )
            .join(
                CatBankingInstitution,
                Payment.cat_banking_institution_id
                == CatBankingInstitution.cat_banking_institution_id,
                isouter=True,
            )
            .join(Customers, Customers.customer_id == Payment.customer_id)
            .join(
                CustomersIntegration,
                CustomersIntegration.customer_integration_id
                == Payment.customer_integration_id,
                isouter=True,
            )
            .join(
                CatFormaPagoSat,
                Payment.cat_formapago_sat_id == CatFormaPagoSat.cat_formapago_sat_id,
                isouter=True,
            )
        )
        stmt_payments = stmt_payments.where(
            Payment.cat_banking_institution_id.isnot(None)
        )
        stmt_payments = stmt_payments.join(
            CatStatus, ObjectStatus.cat_status_id == CatStatus.cat_status_id
        )
        stmt_payments = stmt_payments.where(
            Payment.object_status_id.in_(FILTER_STATUS_PAYMENTS)
        )

        if _filterpaymentinvoice.company_id != None:

            stmt_payments = stmt_payments.where(
                Payment.company_id == _filterpaymentinvoice.company_id
            )

        if _filterpaymentinvoice.customer_integration_id:
            stmt_payments = stmt_payments.where(
                Payment.customer_integration_id
                == _filterpaymentinvoice.customer_integration_id
            )
        elif _filterpaymentinvoice.customer_id:
            stmt_payments = stmt_payments.where(
                and_(
                    Payment.customer_id == _filterpaymentinvoice.customer_id,
                    Payment.customer_integration_id.is_(None),
                )
            )

        if (
            _filterpaymentinvoice.date_init != None
            and _filterpaymentinvoice.date_end != None
        ):

            starting, ending = self.formattedStartEndDate(
                _filterpaymentinvoice.date_init, _filterpaymentinvoice.date_end
            )

            stmt_payments = stmt_payments.filter(
                text("payment.payment_date between :starting and :ending")
            ).params(starting=starting, ending=ending)

        if (
            _filterpaymentinvoice.date_init != None
            and _filterpaymentinvoice.date_end == None
        ):

            starting, _ = self.formattedStartEndDate(
                _filterpaymentinvoice.date_init, None
            )

            stmt_payments = stmt_payments.filter(
                text("payment.payment_date >=:starting")
            ).params(starting=starting)

        elif (
            _filterpaymentinvoice.date_init == None
            and _filterpaymentinvoice.date_end != None
        ):

            _, ending = self.formattedStartEndDate(None, _filterpaymentinvoice.date_end)

            stmt_payments = stmt_payments.filter(
                text(" payment.payment_date <=:ending")
            ).params(ending=ending)

        payments_total_records = self.session.scalar(
            select(func.count()).select_from(stmt_payments)
        )

        stmt_payments = stmt_payments.order_by(asc(Payment.payment_date))
        stmt_payments = stmt_payments.offset(_filterpaymentinvoice.offset).limit(
            _filterpaymentinvoice.limit
        )

        payments = self.session.execute(stmt_payments).all()

        return {"payments": payments, "payments_total_records": payments_total_records}

    def formattedStartEndDate(self, start_date: str, end_date: str):
        oldformat = "%d/%m/%Y"
        starting = None
        ending = None

        if start_date:
            d_start = datetime.strptime(start_date, oldformat)
            starting = d_start.strftime("%Y-%m-%d")
            starting = f"{starting} 00:00:00"

        if end_date:
            d_end = datetime.strptime(end_date, oldformat)
            ending = d_end.strftime("%Y-%m-%d")
            ending = f"{ending} 23:59:59"

        return starting, ending

    def create_relationship_payment_invoice(self, payment_invoice_row: dict):

        try:

            invoice_row = PaymentInvoice(**payment_invoice_row)

            self.session.add(invoice_row)
            self.session.flush()

        except Exception as e:

            self.logger.error(e)
            raise Exception(f"{e}")

    def update_invoice_status(
        self, invoice_id: str, created_by: str, invoice_amount_available: Boolean
    ):

        try:

            stmt_invoice = select(Invoice).where(Invoice.invoice_id == invoice_id)
            result = self.session.exec(stmt_invoice)
            invoice_model = result.one()

            invoice_model.updated_by = created_by
            invoice_model.updated_at = pendulum.now(TZ)

            if not invoice_amount_available:

                uuid_payed = Facturas.PAGADA.value

                invoice_model.object_status_id = uuid_payed

            else:

                uuid_pending = Facturas.PAGADA_PARCIALMENTE.value

                invoice_model.object_status_id = uuid_pending

            self.session.add(invoice_model)
            self.session.flush()
        except Exception as e:

            self.logger.error(e)
            raise Exception(f"{e}")

    def update_payment_status(
        self, payment_id: str, created_by: str, payment_amount_available: Boolean
    ):

        try:

            stmt_payment = select(Payment).where(Payment.payment_id == payment_id)
            result = self.session.exec(stmt_payment)
            payment_model = result.one()

            payment_model.updated_by = created_by
            payment_model.updated_at = pendulum.now(TZ)

            if not payment_amount_available:

                uuid_payed = Pagos.TOTALMENTE_APLICADO_COPAN.value

                payment_model.object_status_id = uuid_payed

            else:

                uuid_pending = Pagos.PARCIALMENTE_APLICADO_COPAN.value
                payment_model.object_status_id = uuid_pending

            self.session.add(payment_model)
            self.session.flush()
        except Exception as e:

            self.logger.error(e)
            raise Exception(f"{e}")

    def update_payment_invoice_amount(
        self, payment_invoice_model: PaymentInvoice, amount_to_relate, created_by: str
    ):

        try:

            payment_invoice_model.amount_related = amount_to_relate
            payment_invoice_model.updated_by = created_by
            payment_invoice_model.updated_at = pendulum.now(TZ)

            self.session.add(payment_invoice_model)
            self.session.flush()
        except Exception as e:

            self.logger.error(e)
            raise Exception(f"{e}")

    def update_only_payment(
        self, data: RequestRPaymentInvoice, payment_amount_available: bool
    ):

        try:

            stmt_payment = select(Payment).where(
                Payment.payment_id == data.payments_list[0].payment_id
            )
            result = self.session.exec(stmt_payment)
            payment_model = result.one()

            if payment_amount_available:

                uuid_pending = Pagos.PARCIALMENTE_APLICADO_COPAN.value

                payment_model.object_status_id = uuid_pending
                payment_model.updated_by = data.created_by
                payment_model.updated_at = pendulum.now(TZ)

            else:

                uuid_payed = Pagos.TOTALMENTE_APLICADO_COPAN.value

                payment_model.object_status_id = uuid_payed
                payment_model.updated_by = data.created_by
                payment_model.updated_at = pendulum.now(TZ)

            self.session.add(payment_model)
            self.session.flush()

        except Exception as e:

            self.logger.error(e)
            raise Exception(f"{e}")

    def update_only_invoice(
        self, data: RequestRPaymentInvoice, invoice_amount_available: bool
    ):

        try:

            stmt_invoice = select(Invoice).where(
                Invoice.invoice_id == data.invoices_list[0].invoice_id
            )
            result = self.session.exec(stmt_invoice)
            invoice_model = result.one()

            invoice_model.updated_by = data.created_by
            invoice_model.updated_at = pendulum.now(TZ)

            if invoice_amount_available:

                uuid_pending = Facturas.PAGADA_PARCIALMENTE.value

                invoice_model.object_status_id = uuid_pending

            else:

                uuid_payed = Facturas.PAGADA.value

                invoice_model.object_status_id = uuid_payed

            self.session.add(invoice_model)
            self.session.flush()

        except Exception as e:

            self.logger.error(e)
            raise Exception(f"{e}")

    def verify_available_invoice(self, invoice_id: str):

        try:
            stmt_amount_related_invoices = (
                select(
                    PaymentInvoice.invoice_id,
                    func.sum(
                        (
                            text(
                                "(SELECT CASE WHEN cat_conversion_type.operation='*' THEN coalesce(payment_invoice.amount_total, 1) / coalesce(payment_invoice.exchange_rate, 1) WHEN cat_conversion_type.operation='/' THEN coalesce(payment_invoice.amount_total, 1) * coalesce(payment_invoice.exchange_rate, 1) ELSE payment_invoice.amount_total END)"
                            )
                        )
                    ).label("amount_related"),
                    func.sum(PaymentInvoice.financial_expense).label(
                        "financial_expense"
                    ),
                )
                .select_from(PaymentInvoice)
                .join(
                    cat_conversion_type,
                    PaymentInvoice.cat_conversion_type_id
                    == cat_conversion_type.cat_conversion_type_id,
                    isouter=True,
                )
                .group_by(PaymentInvoice.invoice_id)
                .subquery()
            )

            stmt_amount_related_credit_notes = (
                select(
                    CreditNoteInvoice.invoice_id,
                    func.coalesce(func.sum(CreditNoteInvoice.total_related), 0).label(
                        "amount_related"
                    ),
                )
                .group_by(CreditNoteInvoice.invoice_id)
                .subquery()
            )

            stmt = (
                select(
                    Invoice.invoice_id,
                    func.coalesce(Invoice.total, 0),
                    (
                        func.coalesce(
                            stmt_amount_related_credit_notes.c.amount_related, 0
                        )
                        + (
                            func.coalesce(
                                stmt_amount_related_invoices.c.amount_related, 0
                            )
                            + func.coalesce(
                                stmt_amount_related_invoices.c.financial_expense, 0
                            )
                        )
                    ),
                )
                .join(
                    stmt_amount_related_invoices,
                    Invoice.invoice_id == stmt_amount_related_invoices.c.invoice_id,
                    isouter=True,
                )
                .join(
                    stmt_amount_related_credit_notes,
                    Invoice.invoice_id == stmt_amount_related_credit_notes.c.invoice_id,
                    isouter=True,
                )
            )

            stmt = stmt.where(Invoice.invoice_id == invoice_id)

            result = self.session.exec(stmt).first()

            if not result:

                raise Exception(f"{ErrorMessage.INVOICE_NO_FOUND.value} {invoice_id}")

            invoice_id, total_invoice, related_amount_invoice = result

            return total_invoice, related_amount_invoice

        except Exception as e:
            raise Exception(f"{e}")

    def verify_available_payment(self, payment_id: str):

        try:
            stmt_amount_related_payments = (
                select(
                    PaymentInvoice.payment_id,
                    func.sum(PaymentInvoice.amount_total).label("amount_related"),
                    func.sum(PaymentInvoice.financial_expense).label(
                        "financial_expense_related"
                    ),
                )
                .group_by(PaymentInvoice.payment_id)
                .subquery()
            )

            stmt = select(
                Payment.payment_id,
                (
                    func.coalesce(Payment.total_amount, 0)
                    + func.coalesce(Payment.financial_expense, 0)
                ),
                func.coalesce(
                    (stmt_amount_related_payments.c.amount_related),
                    0,
                )
                + func.coalesce(
                    (stmt_amount_related_payments.c.financial_expense_related),
                    0,
                ),
            ).join(
                stmt_amount_related_payments,
                Payment.payment_id == stmt_amount_related_payments.c.payment_id,
                isouter=True,
            )

            stmt = stmt.where(Payment.payment_id == payment_id)

            result = self.session.exec(stmt).first()

            if not result:

                raise Exception(f"{ErrorMessage.PAYMENT_NO_FOUND.value} {payment_id}")

            (
                payment_id,
                total_amount,
                amount_related_payment,
            ) = result

            return total_amount, amount_related_payment

        except Exception as e:
            raise Exception(f"{e}")

    def get_relationship_payment_invoice(self, invoice_id, payment_id=None):

        try:
            stmt_verify_exist_relationship = select(PaymentInvoice)

            if invoice_id:
                stmt_verify_exist_relationship = stmt_verify_exist_relationship.where(
                    PaymentInvoice.invoice_id == invoice_id
                )
            if payment_id:
                stmt_verify_exist_relationship = stmt_verify_exist_relationship.where(
                    PaymentInvoice.payment_id == payment_id
                )

            result = self.session.exec(stmt_verify_exist_relationship).all()

            return result
        except Exception as e:
            raise Exception(f"{e}")

    def store_data(self):
        self.session.commit()

    def apply_rollback(self):
        self.session.rollback()

    def get_relationship_payment_invoice_id(self, payment_invoice_id: str):

        query = (
            select(
                Invoice.subtotal.label("subtotal"),
                Invoice.subsidiary_id.label("subsidiary_id"),
                Payment.total_amount.label("total_amount"),
                PaymentInvoice.invoice_id.label("invoice_id"),
                PaymentInvoice.payment_id.label("payment_id"),
                PaymentInvoice.payment_invoice_relation_date.label(
                    "payment_invoice_relation_date"
                ),
                ContractInvoice.contract_id.label("contract_id"),
                PaymentInvoice.amount_related.label("amount_related"),
                CatTaxes.tax_number.label("tax_number"),
            )
            .join(Invoice, Invoice.invoice_id == PaymentInvoice.invoice_id)
            .join(Payment, Payment.payment_id == PaymentInvoice.payment_id)
            .join(
                ContractInvoice,
                ContractInvoice.invoice_id == PaymentInvoice.invoice_id,
                isouter=True,
            )
            .join(CatTaxes, CatTaxes.cat_tax_id == PaymentInvoice.tax_id)
            .where(PaymentInvoice.payment_invoice_id == payment_invoice_id)
        )
        payment_invoice = self.session.exec(query).one_or_none()

        return payment_invoice

    def get_conversion_type_id(self, cat_conversion_type_id):
        query = select(cat_conversion_type).where(
            cat_conversion_type.cat_conversion_type_id == cat_conversion_type_id
        )
        return self.session.exec(query).one_or_none()

    def get_relationship_payment_payment_id(self, payment_id):
        balance = 0
        try:

            payment_invoice_related = (
                select(
                    PaymentInvoice.payment_id,
                    func.sum(PaymentInvoice.amount_related).label("total_related"),
                )
                .group_by(PaymentInvoice.payment_id)
                .subquery()
            )
            query = (
                select(
                    func.coalesce(payment_invoice_related.c.total_related, 0).label(
                        "total_related"
                    ),
                    func.coalesce(Payment.subtotal_amount, 0).label("subtotal_amount"),
                )
                .join(
                    payment_invoice_related,
                    payment_invoice_related.c.payment_id == Payment.payment_id,
                    isouter=True,
                )
                .where(Payment.payment_id == payment_id)
            )

            result = self.session.exec(query).one_or_none()

            if result:
                balance = Decimal(result.subtotal_amount) - Decimal(
                    result.total_related
                )

            return balance

        except Exception as e:
            logging.error(f"get_relationship_payment_payment_id: {e}")
            raise ErrorMessage.PAYMENT_NO_FOUND.value

    def get_relationship_payment_invoice_detail(self, payment_id):

        try:
            result = []
            subqueryCurrency = select(
                CatMonedaSat.cat_moneda_sat_id, CatMonedaSat.short_name
            ).subquery()

            currency_invoice = alias(subqueryCurrency, name="currency_invoice")
            currency_payment = alias(subqueryCurrency, name="currency_payment")

            query = (
                select(
                    PaymentInvoice.payment_invoice_id.label("payment_invoice_id"),
                    InvoiceFixData.formatted_folio.label("formatted_folio"),
                    func.coalesce(
                        CustomersIntegration.short_name, Customers.short_name
                    ).label("short_name"),
                    Invoice.date_invoice.label("date_invoice"),
                    Contract.short_name.label("contract_short_name"),
                    PaymentInvoice.reference_bankfeed.label("reference_bankfeed"),
                    CatTaxes.tax_percentage.label("tax_percentage"),
                    Invoice.total.label("total"),
                    Invoice.subtotal.label("subtotal"),
                    (
                        func.coalesce(PaymentInvoice.amount_total, 0)
                        + func.coalesce(PaymentInvoice.financial_expense, 0)
                    ).label("invoice_related_amount"),
                    func.coalesce(PaymentInvoice.exchange_rate, 1).label(
                        "exchange_rate"
                    ),
                    currency_invoice.c.short_name.label("currency_invoice"),
                    currency_payment.c.short_name.label("currency_payment"),
                )
                .join(PaymentInvoice, PaymentInvoice.invoice_id == Invoice.invoice_id)
                .join(InvoiceFixData, Invoice.invoice_id == InvoiceFixData.invoice_id)
                .join(Customers, Customers.customer_id == InvoiceFixData.customer_id)
                .join(
                    CustomersIntegration,
                    CustomersIntegration.customer_integration_id
                    == InvoiceFixData.customer_integration_id,
                    isouter=True,
                )
                .join(CatTaxes, CatTaxes.cat_tax_id == Invoice.iva_cat_taxes_id)
                .join(
                    ContractInvoice,
                    ContractInvoice.invoice_id == Invoice.invoice_id,
                    isouter=True,
                )
                .join(
                    Contract,
                    Contract.contract_id == ContractInvoice.contract_id,
                    isouter=True,
                )
                .join(
                    currency_invoice,
                    currency_invoice.c.cat_moneda_sat_id == Invoice.cat_moneda_sat_id,
                )
                .join(
                    currency_payment,
                    currency_payment.c.cat_moneda_sat_id
                    == PaymentInvoice.cat_moneda_sat_id,
                )
            )

            query = query.where(PaymentInvoice.payment_id == payment_id)

            payment_invoice_detail = self.session.exec(query).all()
            if len(payment_invoice_detail) > 0:

                for item in payment_invoice_detail:
                    result.append(
                        {
                            "payment_invoice_id": item.payment_invoice_id,
                            "formatted_folio": (
                                item.formatted_folio
                                if item.formatted_folio
                                else WITHOUT_FOLIO
                            ),
                            "short_name": item.short_name,
                            "date_invoice": (item.date_invoice),
                            "contract_short_name": (
                                item.contract_short_name
                                if item.contract_short_name
                                else WITHOUT_CONTRACT
                            ),
                            "reference_bankfeed": item.reference_bankfeed,
                            "tax_percentage": (item.tax_percentage),
                            "total": (item.total if item.total else 0),
                            "subtotal": (item.subtotal if item.subtotal else 0),
                            "invoice_related_amount": (
                                item.invoice_related_amount
                                if item.invoice_related_amount
                                else 0
                            ),
                            "exchange_rate": item.exchange_rate,
                            "currency_invoice": item.currency_invoice,
                            "currency_payment": item.currency_payment,
                        }
                    )

            return result

        except Exception as e:
            logging.error(f"get_relationship_payment_invoice_detail: {e}")
            raise ErrorMessage.PAYMENT_NO_FOUND.value

    def get_invoice_retention(self, invoice):
        query = (
            select(
                CatTaxes.tax_number,
                Invoice.subtotal,
                Invoice.iva_amount,
                Invoice.total,
                func.coalesce(Invoice.iva_amount_withheld, 0).label("retention"),
            )
            .join(CatTaxes, CatTaxes.cat_tax_id == Invoice.iva_cat_taxes_id)
            .where(Invoice.invoice_id == invoice)
        )

        return self.session.exec(query).one_or_none()

    def Update_GF(self, payments):
        try:

            for payment in payments:

                get_GF_relation = (
                    select(func.coalesce(func.sum(PaymentInvoice.financial_expense), 0))
                    .where(PaymentInvoice.payment_id == payment.payment_id)
                    .group_by(PaymentInvoice.payment_id)
                )

                result = self.session.exec(get_GF_relation).one_or_none()

                if Decimal(payment.financial_expense) == result:
                    query = select(Payment).where(
                        Payment.payment_id == payment.payment_id
                    )

                    payment_data = self.session.exec(query).one_or_none()

                    if payment_data:
                        payment_data.financial_expense_apply = True
                        self.session.add(payment_data)

        except Exception as e:
            logging.error(f"validate_GF: {e}")

    def Validate_GF(self, payment):
        try:
            get_GF_relation = (
                select(func.coalesce(func.sum(PaymentInvoice.financial_expense), 0))
                .where(PaymentInvoice.payment_id == payment)
                .group_by(PaymentInvoice.payment_id)
            )

            result = self.session.exec(get_GF_relation).one_or_none()
            return result

        except Exception as e:
            logging.error(f"validate_GF: {e}")
            raise ErrorMessage.PAYMENT_NO_FOUND.value

    def get_document_by_id(self, model, ids):

        if model == Payment:
            query = (
                select(
                    Payment.payment_id,
                    Payment.object_status_id,
                    Payment.payment_date,
                    Payment.created_by,
                    Payment.created_at,
                    Payment.reference_bankfeed,
                    Payment.total_amount,
                    Customers.name,
                    Customers.short_name,
                    CatBankingInstitution.short_name.label("bank_short_name"),
                    CatFormaPagoSat.name.label("formapago_short_name"),
                    CatMonedaSat.short_name.label("moneda_short_name"),
                )
                .join(Customers, Customers.customer_id == Payment.customer_id)
                .join(
                    CatBankingInstitution,
                    CatBankingInstitution.cat_banking_institution_id
                    == Payment.cat_banking_institution_id,
                )
                .join(
                    CatFormaPagoSat,
                    CatFormaPagoSat.cat_formapago_sat_id
                    == Payment.cat_formapago_sat_id,
                )
                .join(
                    CatMonedaSat,
                    CatMonedaSat.cat_moneda_sat_id == Payment.cat_moneda_sat_id,
                )
                .where(Payment.payment_id.in_(ids))
            )

        elif model == Invoice:
            query = select(Invoice.invoice_id, Invoice.object_status_id).where(
                Invoice.invoice_id.in_(ids)
            )
        else:
            query = select(PaymentInvoice).where(
                PaymentInvoice.payment_invoice_id.in_(ids)
            )

        result = self.session.exec(query).all()

        return result

    def validate_PaymentReceipt(self, payment_id, invoice_id=None):
        """
        Validación para complementos de Pago \n
        Parámetros payment_id \n
        Retorna Bandera true o false \n
        FALSE = NO se puede Desaplicar \n TRUE = SE puede Desaplicar
        """
        query = select(PaymentReceipt.is_available).where(
            PaymentReceipt.payment_id == payment_id
        )

        if invoice_id:
            query = query.where(PaymentReceipt.invoice_id == invoice_id)

        is_available = self.session.exec(query).all()
        if is_available:

            for available in is_available:
                if str(available).lower() == "false":
                    return False

            return True

        else:
            return True

    def calc_invoice_balance_on_payment_disapply(
        self, payment_invoice_id: str
    ) -> Decimal:
        query = select(PaymentInvoice).where(
            PaymentInvoice.payment_invoice_id == payment_invoice_id
        )
        payment_invoice = self.session.exec(query).one()
        query_invoice = select(Invoice.invoice_id, Invoice.balance).where(
            Invoice.invoice_id == payment_invoice.invoice_id
        )
        invoice = self.session.exec(query_invoice).one()
        balance = round(invoice.balance + payment_invoice.amount_total, 2)
        return Decimal(balance)


class IdentifiedPaymentsRepository:
    def __init__(self, session) -> None:
        self.session = session
        self.logger = logging.getLogger(__name__)

    def add_identified_payment(self, identified_payments_data):
        identified_payments_list = identified_payments_data.get(
            "identified_payments"
        ) or identified_payments_data.get("idenfied_payments", [])

        for payment_data in identified_payments_list:
            cat_forma_pago_uuid = payment_data.get("cat_formapago_sat_id")
            if not cat_forma_pago_uuid and payment_data.get("cat_formapago_sat"):
                result = self.session.exec(
                    select(CatFormaPagoSat.cat_formapago_sat_id).where(
                        CatFormaPagoSat.short_name == payment_data["cat_formapago_sat"]
                    )
                ).first()
                cat_forma_pago_uuid = result if result else None

            concept_payment_uuid = payment_data.get("cat_concept_payment_id")
            if not concept_payment_uuid and payment_data.get("cat_concept_payment"):
                result = self.session.exec(
                    select(ConceptPayment.cat_concept_payment_id).where(
                        ConceptPayment.description
                        == payment_data["cat_concept_payment"]
                    )
                ).first()
                concept_payment_uuid = result if result else None

            processed_data = {
                "identified_payment_id": payment_data.get("identified_payment_id", ""),
                "week": int(payment_data.get("week", 0)),
                "payment_date": payment_data.get("payment_date", ""),
                "customer_short_name": payment_data.get("customer_short_name", ""),
                "customer_name": payment_data.get("customer_name", ""),
                "exchange_rate": float(payment_data.get("exchange_rate", "0.00")),
                "payment_amount": float(
                    payment_data.get("payment_amount", "0").replace(",", "")
                ),
                "payment_amount_mxn": float(
                    payment_data.get("payment_amount_mxn", "0").replace(",", "")
                ),
                "bussines_area": payment_data.get("bussines_area", ""),
                "banking_institution": payment_data.get("banking_institution", ""),
                "bank_account": payment_data.get("bank_account", ""),
                "reference": payment_data.get("reference", ""),
                "company_name": payment_data.get("company_name", ""),
                "business_area_id": int(payment_data.get("business_area_id", 0)),
                "target_account": payment_data.get("target_account", ""),
                "wsi_folio": payment_data.get("wsi_folio", ""),
                "payment_method": payment_data.get("payment_method", ""),
                "tax_percentage": float(payment_data.get("tax_percentage", "0.00")),
                "created_by": payment_data.get("created_by"),
                "updated_by": payment_data.get("updated_by"),
                "payment_id": payment_data.get("payment_id"),
                "cat_formapago_sat_id": cat_forma_pago_uuid,
                "cat_concept_payment_id": concept_payment_uuid,
            }

            identified_payment = IdentifiedPayments(**processed_data)
            self.session.add(identified_payment)

    def exist_identified_payment_in_payment_sap(self, identified_payments_list):
        sap_payments_query = select(Payment).where(Payment.created_by == "SAP")
        sap_payments = self.session.execute(sap_payments_query).scalars().all()

        if not sap_payments:
            return []

        matched = []

        for identified_payment in identified_payments_list:
            raw_bank_account = identified_payment.get("bank_account") or ""
            raw_reference = identified_payment.get("reference") or ""
            payment_date_str = identified_payment.get("payment_date") or ""

            bank_account = raw_bank_account.strip().lstrip("0")
            reference_value = "".join(raw_reference.strip().split()).upper()

            try:
                payment_date = (
                    datetime.strptime(payment_date_str, "%m/%d/%Y").date()
                    if payment_date_str
                    else None
                )
            except ValueError:
                continue

            amount_value = identified_payment.get("payment_amount")
            amount_value = float(amount_value.replace(",", "")) if amount_value else 0

            for sap in sap_payments:
                if sap.customer_id:
                    continue

                sap_reference = "".join((sap.description or "").split()).upper()
                sap_account_clean = (sap.bank_account or "").strip().lstrip("0")
                incoming_account_clean = bank_account.lstrip("0")

                if (
                    sap_account_clean == incoming_account_clean
                    and sap_reference == reference_value
                    and sap.payment_date == payment_date
                    and float(sap.total_amount) == amount_value
                ):
                    matched.append(
                        {**identified_payment, "payment_id": str(sap.payment_id)}
                    )
                    break

        return matched

    def create_relationship_payment_with_customer(self, identified_payments_list):
        if not identified_payments_list:
            return

        payment_ids = [
            p.get("payment_id") for p in identified_payments_list if p.get("payment_id")
        ]
        if not payment_ids:
            return

        with self.session.no_autoflush:
            payments_query = select(Payment).where(Payment.payment_id.in_(payment_ids))
            sap_payments = self.session.execute(payments_query).scalars().all()
            sap_payments_map = {str(p.payment_id): p for p in sap_payments}

            if not sap_payments_map:
                return

            customer_names = {
                p["customer_short_name"] for p in identified_payments_list
            }
            customers_query = select(Customers.customer_id, Customers.short_name).where(
                Customers.short_name.in_(customer_names)
            )
            customer_rows = self.session.execute(customers_query).all()
            customers_map = {
                short_name: customer_id for customer_id, short_name in customer_rows
            }

            tax_percentages = {
                float(p["tax_percentage"])
                for p in identified_payments_list
                if p.get("tax_percentage")
            }

            taxes_query = select(CatTaxes.cat_tax_id, CatTaxes.tax_percentage).where(
                CatTaxes.tax_percentage.in_(tax_percentages)
            )
            tax_rows = self.session.execute(taxes_query).all()
            taxes_map = {
                float(tax_percentage): cat_tax_id
                for cat_tax_id, tax_percentage in tax_rows
            }

            formapago_short_names = {
                p["cat_formapago_sat"]
                for p in identified_payments_list
                if p.get("cat_formapago_sat")
            }
            concept_payment_descriptions = {
                p["cat_concept_payment"]
                for p in identified_payments_list
                if p.get("cat_concept_payment")
            }

            formapago_query = select(
                CatFormaPagoSat.short_name, CatFormaPagoSat.cat_formapago_sat_id
            ).where(CatFormaPagoSat.short_name.in_(formapago_short_names))
            formapago_rows = self.session.execute(formapago_query).all()
            formapago_map = {
                short_name: cat_formapago_sat_id
                for short_name, cat_formapago_sat_id in formapago_rows
            }

            concept_payment_query = select(
                ConceptPayment.short_name, ConceptPayment.cat_concept_payment_id
            ).where(ConceptPayment.short_name.in_(concept_payment_descriptions))
            concept_payment_rows = self.session.execute(concept_payment_query).all()
            concept_payment_map = {
                description: cat_concept_payment_id
                for description, cat_concept_payment_id in concept_payment_rows
            }

            for identified_payment in identified_payments_list:
                payment_id = identified_payment.get("payment_id")
                customer_short_name = identified_payment.get(
                    "customer_short_name", ""
                ).strip()
                tax_percentage_str = identified_payment.get(
                    "tax_percentage", "0"
                ).strip()
                amount_str = (
                    identified_payment.get("payment_amount", "0")
                    .replace(",", "")
                    .strip()
                )

                try:
                    payment_amount = float(amount_str)
                    tax_percentage = float(tax_percentage_str)
                except ValueError:
                    continue

                customer_id = customers_map.get(customer_short_name)
                cat_tax_id = taxes_map.get(tax_percentage)
                payment = sap_payments_map.get(payment_id)

                if customer_id and payment:
                    tax_amount = round(payment_amount * (tax_percentage / 100), 2)
                    subtotal_amount = round(payment_amount - tax_amount, 2)

                    payment.customer_id = customer_id
                    payment.tax_amount = tax_amount
                    payment.subtotal_amount = subtotal_amount
                    payment.balance = payment_amount

                    payment.updated_by = identified_payment.get("updated_by")
                    payment.updated_at = datetime.now()

                    if cat_tax_id:
                        payment.cat_tax_id = cat_tax_id

                    cat_formapago_sat = identified_payment.get("cat_formapago_sat")
                    if cat_formapago_sat:
                        payment.cat_formapago_sat_id = formapago_map.get(
                            cat_formapago_sat
                        )

                    cat_concept_payment = identified_payment.get("cat_concept_payment")
                    if cat_concept_payment:
                        payment.cat_concept_payment_id = concept_payment_map.get(
                            cat_concept_payment
                        )
                    self.session.add(payment)

    def exist_payment_in_identified_payments(self, session, payment):
        payment_amount = (
            str(Decimal(payment.total_amount)) if payment.total_amount else ""
        )

        if isinstance(payment.payment_date, str):
            try:
                payment_date = datetime.strptime(
                    payment.payment_date, "%Y-%m-%d %H:%M:%S"
                ).date()
            except ValueError:
                try:
                    payment_date = datetime.strptime(
                        payment.payment_date, "%Y-%m-%d"
                    ).date()
                except ValueError:
                    logger.error(f"Formato de fecha inválido: {payment.payment_date}")
                    return []
        elif isinstance(payment.payment_date, datetime):
            payment_date = payment.payment_date.date()
        else:
            payment_date = payment.payment_date

        reference = payment.description.strip() if payment.description else ""
        bank_account = payment.bank_account.strip() if payment.bank_account else ""

        query = select(IdentifiedPayments).where(
            and_(
                IdentifiedPayments.payment_amount == payment_amount,
                func.date(IdentifiedPayments.payment_date) == payment_date,
                IdentifiedPayments.reference == reference,
                IdentifiedPayments.bank_account == bank_account,
            )
        )

        result = session.execute(query).scalars().all()

        return result

    def get_proposal_by_customer_invoice_payment(self, filters):
        PAYMENT_STATUSES = [
            PagosCopan.CREADO.value,
            PagosCopan.SIN_APLICAR.value,
            PagosCopan.PARCIALMENTE_APLICADO.value,
        ]
        INVOICE_STATUSES = [
            Facturas.PENDIENTE_DE_PAGO.value,
            Facturas.PAGADA_PARCIALMENTE.value,
        ]
        SUBSIDIARY_NACIONAL = SubsidiariesConstants.NACIONAL.value

        customers_ids = filters.customers_ids or []
        company_ids = filters.company_ids or []
        fecha_inicial = filters.date_init
        fecha_final = filters.date_end

        today = datetime.today().date()
        fecha_inicial = (
            datetime.strptime(fecha_inicial, "%Y-%m-%d").date()
            if fecha_inicial
            else None
        )
        fecha_final = (
            datetime.strptime(fecha_final, "%Y-%m-%d").date() if fecha_final else None
        )

        if fecha_inicial and fecha_final and fecha_final < fecha_inicial:
            return {
                "error": "El rango de fechas es inválido: la fecha final no puede ser menor que la fecha inicial."
            }

        invoice_subquery = (
            select(
                Invoice.invoice_id,
                Invoice.customer_id,
                Invoice.company_id,
                Invoice.total.label("invoice_amount"),
                Invoice.subtotal.label("invoice_subtotal"),
                Invoice.iva_cat_taxes_id.label("invoice_tax_id"),
                Invoice.iva_amount.label("iva_amount"),
                Invoice.balance.label("invoice_balance"),
                Invoice.date_invoice,
                InvoiceFixData.formatted_folio.label("folio"),
                Contract.contract_id.label("contract_id"),
                Contract.short_name.label("contract_short_name"),
                CatMonedaSat.name.label("moneda_invoice"),
                CatMonedaSat.short_name.label("moneda_invoice_short_name"),
                CatStatus.name.label("invoice_status_name"),
            )
            .join(InvoiceFixData, Invoice.invoice_id == InvoiceFixData.invoice_id)
            .join(
                ContractInvoice,
                ContractInvoice.invoice_id == Invoice.invoice_id,
                isouter=True,
            )
            .join(
                Contract,
                Contract.contract_id == ContractInvoice.contract_id,
                isouter=True,
            )
            .join(
                ObjectStatus, Invoice.object_status_id == ObjectStatus.object_status_id
            )
            .join(CatStatus, ObjectStatus.cat_status_id == CatStatus.cat_status_id)
            .join(
                CatMonedaSat,
                Invoice.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id,
                isouter=True,
            )
            .where(Invoice.object_status_id.in_(INVOICE_STATUSES))
            .where(Invoice.subsidiary_id == SUBSIDIARY_NACIONAL)
        )

        if company_ids:
            invoice_subquery = invoice_subquery.where(
                Invoice.company_id.in_(company_ids)
            )
        if customers_ids:
            invoice_subquery = invoice_subquery.where(
                Invoice.customer_id.in_(customers_ids)
            )

        invoice_alias = aliased(invoice_subquery.subquery(), name="inv")

        join_conditions = [
            invoice_alias.c.company_id == Payment.company_id,
            invoice_alias.c.invoice_tax_id == Payment.cat_tax_id,
        ]
        if not customers_ids:
            join_conditions.append(invoice_alias.c.customer_id == Payment.customer_id)

        proposal_query = (
            select(
                Payment.payment_id,
                Payment.payment_date,
                Payment.reference_bankfeed,
                Payment.financial_expense,
                Payment.customer_id,
                Customers.short_name.label("customer_short_name"),
                Customers.name.label("customer_name"),
                Payment.company_id,
                Company.name.label("company_name"),
                Payment.total_amount.label("payment_amount"),
                Payment.balance.label("payment_balance"),
                Payment.cat_tax_id.label("payment_tax_id"),
                CatStatus.name.label("payment_status_name"),
                CatFormaPagoSat.short_name.label("forma_pago"),
                ConceptPayment.description.label("concept_payment"),
                CatMonedaSat.name.label("moneda"),
                CatMonedaSat.short_name.label("moneda_short_name"),
                CatBankingInstitution.name.label("banking_institution"),
                invoice_alias.c.invoice_id,
                invoice_alias.c.customer_id.label("invoice_customer_id"),
                invoice_alias.c.folio,
                invoice_alias.c.date_invoice,
                invoice_alias.c.invoice_amount,
                invoice_alias.c.invoice_subtotal,
                invoice_alias.c.invoice_tax_id,
                invoice_alias.c.iva_amount,
                invoice_alias.c.invoice_balance,
                invoice_alias.c.contract_id,
                invoice_alias.c.contract_short_name,
                invoice_alias.c.moneda_invoice,
                invoice_alias.c.moneda_invoice_short_name,
                invoice_alias.c.invoice_status_name,
            )
            .join(Company, Payment.company_id == Company.company_id)
            .join(Customers, Payment.customer_id == Customers.customer_id)
            .join(
                CatFormaPagoSat,
                Payment.cat_formapago_sat_id == CatFormaPagoSat.cat_formapago_sat_id,
                isouter=True,
            )
            .join(
                ConceptPayment,
                Payment.cat_concept_payment_id == ConceptPayment.cat_concept_payment_id,
                isouter=True,
            )
            .join(
                CatMonedaSat,
                Payment.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id,
                isouter=True,
            )
            .join(
                CatBankingInstitution,
                Payment.cat_banking_institution_id
                == CatBankingInstitution.cat_banking_institution_id,
                isouter=True,
            )
            .join(
                ObjectStatus, Payment.object_status_id == ObjectStatus.object_status_id
            )
            .join(CatStatus, ObjectStatus.cat_status_id == CatStatus.cat_status_id)
            .outerjoin(invoice_alias, and_(*join_conditions))
            .where(Payment.object_status_id.in_(PAYMENT_STATUSES))
            .where(Payment.subsidiary_id == SUBSIDIARY_NACIONAL)
        )

        if company_ids:
            proposal_query = proposal_query.where(Payment.company_id.in_(company_ids))
        if customers_ids:
            proposal_query = proposal_query.where(
                Payment.customer_id.in_(customers_ids)
            )
        if fecha_inicial:
            proposal_query = proposal_query.where(Payment.payment_date >= fecha_inicial)
        if fecha_final:
            proposal_query = proposal_query.where(Payment.payment_date <= fecha_final)
        if filters.payment_id:
            proposal_query = proposal_query.where(
                Payment.payment_id == filters.payment_id
            )

        raw_results = self.session.execute(proposal_query).fetchall()

        valid_results = [
            row
            for row in raw_results
            if row.invoice_id is not None
            and Decimal(str(row.payment_balance or 0)) > 0
            and Decimal(str(row.invoice_balance or 0)) > 0
        ]

        if company_ids and not customers_ids:
            valid_results = [
                row
                for row in valid_results
                if row.customer_id == row.invoice_customer_id
            ]

        if filters.amount_init is not None and filters.amount_end is not None:
            amount_init = Decimal(str(filters.amount_init))
            amount_end = Decimal(str(filters.amount_end))

            if amount_end > amount_init:
                valid_results = [
                    row
                    for row in valid_results
                    if row.moneda_short_name == row.moneda_invoice_short_name
                    and amount_init
                    <= abs(
                        Decimal(str(row.payment_balance or 0))
                        - Decimal(str(row.invoice_balance or 0))
                    )
                    <= amount_end
                ]
            else:
                valid_results = [
                    row
                    for row in valid_results
                    if row.moneda_short_name == row.moneda_invoice_short_name
                    and Decimal(str(row.payment_balance or 0))
                    == Decimal(str(row.invoice_balance or 0))
                ]

        return valid_results

    def get_complete_payment_invoice_mapping(self, payments_ids, invoices_folios):
        def order_by_ids_originals(data, key_index, orden_ids):
            mapa = {str(row[key_index]): row for row in data}
            return [mapa[str(_id)] for _id in orden_ids if str(_id) in mapa]

        query_payments = select(
            Payment.payment_id,
            Payment.customer_id,
            Payment.reference_bankfeed,
            Payment.payment_date,
            Payment.subtotal_amount,
            Payment.total_amount,
            Payment.cat_moneda_sat_id,
        ).where(Payment.payment_id.in_(payments_ids))
        payments = self.session.execute(query_payments).fetchall()
        payments = order_by_ids_originals(payments, 0, payments_ids)

        query_invoices = (
            select(
                InvoiceFixData.formatted_folio,
                InvoiceFixData.invoice_id,
                Invoice.customer_id,
                Invoice.date_invoice,
                Invoice.subtotal,
                Invoice.total,
                Invoice.cat_moneda_sat_id,
            )
            .join(Invoice, Invoice.invoice_id == InvoiceFixData.invoice_id)
            .where(InvoiceFixData.formatted_folio.in_(invoices_folios))
        )
        invoices = self.session.execute(query_invoices).fetchall()

        company_info_query = (
            select(
                PaymentInvoice.payment_id,
                PaymentInvoice.invoice_id,
                InvoiceFixData.short_name.label("company_short_name"),
                InvoiceFixData.name.label("company_name"),
            )
            .join(
                InvoiceFixData, InvoiceFixData.invoice_id == PaymentInvoice.invoice_id
            )
            .where(
                PaymentInvoice.payment_id.in_(payments_ids),
                PaymentInvoice.invoice_id.in_([i.invoice_id for i in invoices]),
            )
        )
        company_infos = self.session.execute(company_info_query).fetchall()

        company_map = {
            (ci.payment_id, ci.invoice_id): {
                "company_short_name": ci.company_short_name,
                "company_name": ci.company_name,
            }
            for ci in company_infos
        }

        errores = []
        for p in payments:
            match_encontrado = any(i.customer_id == p.customer_id for i in invoices)
            if not match_encontrado:
                errores.append(str(p.payment_id))

        if errores:
            return {
                "error": f"Los siguientes payments no tienen invoice con el mismo customer_id: {', '.join(errores)}"
            }

        customer_id = payments[0].customer_id if payments else None

        if not customer_id:
            return {"error": "No se pudo determinar el customer_id desde los payments."}

        customer_query = select(Customers.name, Customers.short_name).where(
            Customers.customer_id == customer_id
        )
        customer = self.session.execute(customer_query).fetchone()
        if not customer:
            return {"error": "No se encontró información del cliente."}

        currency_query = select(
            CatMonedaSat.cat_moneda_sat_id, CatMonedaSat.short_name
        ).where(
            CatMonedaSat.cat_moneda_sat_id.in_(
                set(p.cat_moneda_sat_id for p in payments)
                | set(i.cat_moneda_sat_id for i in invoices)
            )
        )
        currencies = self.session.execute(currency_query).fetchall()
        currency_map = {c.cat_moneda_sat_id: c.short_name for c in currencies}

        exchange_rate_query = select(
            PaymentInvoice.payment_id,
            PaymentInvoice.invoice_id,
            PaymentInvoice.exchange_rate,
        ).where(
            PaymentInvoice.payment_id.in_(payments_ids),
            PaymentInvoice.invoice_id.in_([i.invoice_id for i in invoices]),
        )
        exchange_rates = self.session.execute(exchange_rate_query).fetchall()
        exchange_rate_map = {
            (er.payment_id, er.invoice_id): er.exchange_rate for er in exchange_rates
        }

        relation_query = select(
            PaymentInvoice.payment_id,
            PaymentInvoice.invoice_id,
            PaymentInvoice.amount_related,
            PaymentInvoice.amount_total,
            PaymentInvoice.created_at.label("payment_date"),
            PaymentInvoice.payment_invoice_relation_date,
        ).where(
            PaymentInvoice.payment_id.in_(payments_ids),
            PaymentInvoice.invoice_id.in_([i.invoice_id for i in invoices]),
        )
        relations = self.session.execute(relation_query).fetchall()
        relation_map = {
            (r.payment_id, r.invoice_id): {
                "amount_related": float(r.amount_related or 0),
                "amount_total": float(r.amount_total or 0),
                "payment_aplication_date": (
                    r.payment_date.strftime("%Y-%m-%d") if r.payment_date else "---"
                ),
                "relation_date": (
                    r.payment_invoice_relation_date.strftime("%Y-%m-%d")
                    if r.payment_invoice_relation_date
                    else "---"
                ),
            }
            for r in relations
        }

        payments_list = []
        for p in payments:
            related_invoice_id = next(
                (i.invoice_id for i in invoices if i.customer_id == p.customer_id), None
            )
            exchange_rate = exchange_rate_map.get(
                (p.payment_id, related_invoice_id), 1.0
            )

            company_info = company_map.get((p.payment_id, related_invoice_id), {})

            payments_list.append(
                {
                    "payment_id": p.payment_id,
                    "reference_bankfeed": p.reference_bankfeed,
                    "moneda_payment": currency_map.get(p.cat_moneda_sat_id),
                    "subtotal": float(p.subtotal_amount or 0),
                    "total_amount": float(p.total_amount or 0),
                    "payment_date": p.payment_date.strftime("%Y-%m-%d"),
                    "exchange_rate": float(exchange_rate or 1.0),
                    "company_name": company_info.get("company_name", "---"),
                }
            )

        invoices_list = []
        for i in invoices:
            key = next((k for k in relation_map if k[1] == i.invoice_id), None)
            relation_info = relation_map.get(key, {})
            amount_related = relation_info.get("amount_related", 0)
            amount_total = relation_info.get("amount_total", 0)
            relation_date = relation_info.get("relation_date", "---")
            payment_aplication_date = relation_info.get(
                "payment_aplication_date", "---"
            )

            invoices_list.append(
                {
                    "invoice_id": i.invoice_id,
                    "folio": i.formatted_folio,
                    "contract_short_name": None,
                    "moneda_invoice": currency_map.get(i.cat_moneda_sat_id),
                    "subtotal": float(i.subtotal or 0),
                    "total_amount": float(i.total or 0),
                    "invoice_date": i.date_invoice.strftime("%Y-%m-%d"),
                    "amount_related": amount_related,
                    "amount_total": amount_total,
                    "relation_date": relation_date,
                    "payment_aplication_date": payment_aplication_date,
                }
            )

        contract_query = (
            select(
                ContractInvoice.invoice_id,
                Contract.short_name.label("contract_short_name"),
            )
            .join(Contract, Contract.contract_id == ContractInvoice.contract_id)
            .where(
                ContractInvoice.invoice_id.in_([i["invoice_id"] for i in invoices_list])
            )
        )
        contracts = self.session.execute(contract_query).fetchall()
        contract_map = {c.invoice_id: c.contract_short_name for c in contracts}

        for invoice in invoices_list:
            invoice["contract_short_name"] = contract_map.get(invoice["invoice_id"])

        promissory_notes_query = (
            select(
                PromissoryNote.promissory_note_id,
                PromissoryNote.promissory_note_type_id,
                InvoiceFixData.formatted_folio,
                func.coalesce(InvoicePromissoryNote.related_amount, 0).label(
                    "related_amount"
                ),
            )
            .join(
                InvoicePromissoryNote,
                InvoicePromissoryNote.promissory_note_id
                == PromissoryNote.promissory_note_id,
            )
            .join(
                InvoiceFixData,
                InvoiceFixData.invoice_id == InvoicePromissoryNote.invoice_id,
            )
            .where(InvoiceFixData.formatted_folio.in_(invoices_folios))
        )
        promissory_notes = self.session.execute(promissory_notes_query).fetchall()

        promissory_note_type_ids = {p.promissory_note_type_id for p in promissory_notes}

        promissory_note_type_query = select(
            PromissoryNoteType.promissory_note_type_id,
            PromissoryNoteType.name,
            PromissoryNoteType.short_name,
        ).where(
            PromissoryNoteType.promissory_note_type_id.in_(promissory_note_type_ids)
        )
        promissory_note_types = self.session.execute(
            promissory_note_type_query
        ).fetchall()

        promissory_note_type_map = {
            p.promissory_note_type_id: {"name": p.name, "short_name": p.short_name}
            for p in promissory_note_types
        }

        promissory_notes_list = []
        for p in promissory_notes:
            note_type = promissory_note_type_map.get(
                p.promissory_note_type_id, {"name": None, "short_name": None}
            )
            promissory_notes_list.append(
                {
                    "promissory_note_id": p.promissory_note_id,
                    "formatted_folio": p.formatted_folio,
                    "promissory_note_type": note_type["name"],
                    "promissory_note_type_short_name": note_type["short_name"],
                    "related_amount": float(p.related_amount),
                }
            )

        response = {
            "data": {
                "customer_id": customer_id,
                "customer_name": customer.name,
                "customer_short_name": customer.short_name,
                "payments": payments_list,
                "invoices": invoices_list,
                "promissory_notes": promissory_notes_list,
            }
        }

        return response

    def get_related_payment_ids(self):
        query = (
            select(IdentifiedPayments.payment_id)
            .join(Payment, Payment.payment_id == IdentifiedPayments.payment_id)
            .where(
                IdentifiedPayments.payment_id.isnot(None),
                Payment.customer_id.isnot(None),
            )
        )
        results = self.session.execute(query).scalars().all()
        return set(str(pid) for pid in results if pid)

    def get_existing_identified_payment_ids(self, ids: list[str]) -> set[str]:
        query = select(IdentifiedPayments.identified_payment_id).where(
            IdentifiedPayments.identified_payment_id.in_(ids)
        )
        results = self.session.execute(query).scalars().all()
        return set(str(r) for r in results if r)

    def assign_payment_id_to_first_identified(
        self, payment_id, identified_payments_list
    ):
        for identified in identified_payments_list:
            if not identified.payment_id:
                identified.payment_id = payment_id
                self.session.add(identified)
                break

    def update_formapago_concept_payment(self, identified_payments_list, updated_by):
        if not identified_payments_list:
            return []

        payment_ids = [
            p.get("identified_payment_id")
            for p in identified_payments_list
            if p.get("identified_payment_id")
        ]

        payments = (
            self.session.execute(
                select(Payment).where(Payment.payment_id.in_(payment_ids))
            )
            .scalars()
            .all()
        )
        payments_map = {str(p.payment_id): p for p in payments}

        identified_payments = (
            self.session.execute(
                select(IdentifiedPayments).where(
                    IdentifiedPayments.payment_id.in_(payment_ids)
                )
            )
            .scalars()
            .all()
        )
        identified_payments_map = {str(p.payment_id): p for p in identified_payments}

        current_time = datetime.now()
        updated_payments = []

        for item in identified_payments_list:
            payment_id = item.get("identified_payment_id")
            formapago_id = item.get("cat_formapago_sat")
            concept_payment_id = item.get("cat_concept_payment")

            payment = payments_map.get(payment_id)
            identified_payment = identified_payments_map.get(payment_id)

            if payment:
                if formapago_id:
                    payment.cat_formapago_sat_id = formapago_id
                if concept_payment_id:
                    payment.cat_concept_payment_id = concept_payment_id
                payment.updated_by = updated_by
                payment.updated_at = current_time
                self.session.add(payment)
                updated_payments.append(payment)

            if identified_payment:
                if formapago_id:
                    identified_payment.cat_formapago_sat_id = formapago_id
                if concept_payment_id:
                    identified_payment.cat_concept_payment_id = concept_payment_id
                identified_payment.updated_by = updated_by
                identified_payment.updated_at = current_time
                self.session.add(identified_payment)

        return updated_payments

    from datetime import datetime

    def update_customer_id_for_payment(
        self,
        payment_id,
        customer_id,
        tax_amount=None,
        subtotal_amount=None,
        cat_tax_id=None,
        cat_formapago_sat_id=None,
        cat_concept_payment_id=None,
        updated_by=None,
        balance=None,
    ):
        payment = self.session.get(Payment, payment_id)
        if payment:
            payment.customer_id = customer_id

            if tax_amount is not None:
                payment.tax_amount = tax_amount
            if subtotal_amount is not None:
                payment.subtotal_amount = subtotal_amount
            if cat_tax_id is not None:
                payment.cat_tax_id = cat_tax_id
            if cat_formapago_sat_id is not None:
                payment.cat_formapago_sat_id = cat_formapago_sat_id
            if cat_concept_payment_id is not None:
                payment.cat_concept_payment_id = cat_concept_payment_id

            payment.balance = balance
            payment.updated_at = datetime.now()
            payment.updated_by = updated_by
            self.session.add(payment)
