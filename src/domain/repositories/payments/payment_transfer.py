import logging
from decimal import Decimal
from typing import List
from venv import logger
import pendulum
from sqlalchemy import cast
from sqlalchemy.orm import aliased
from sqlmodel import String, and_, case, func, literal, select
from uuid_extensions import uuid7

from domain.entities.catalogs.cat_banking_institutions import \
    CatBankingInstitution
from sqlalchemy.orm import aliased
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.subsidiary_companies import SubsidiaryCompanies
from domain.entities.companies.company import Company
from domain.entities.companies.subsidiary import Subsidiaries
from domain.entities.customers.customers import Customers
from domain.entities.models import PaymentInvoice
from domain.entities.payments.bank_deposit import BankDeposit
from domain.entities.payments.payments import Payment
from domain.utils.constants import (
    TZ, Events, Subsidiaries as SubsidiariesConstants
)
from domain.utils.responses import PaginationTest
from domain.utils.status_enums import Generico, PagosCopan
from domain.repositories.payments.payments import CatTaxesRepository
from collections import defaultdict

class PaymentTransferRepository:

    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
        self.logger = logging.getLogger(__name__)

    def is_valid_bank_deposit(self, payment):
        validations = [
            "company_id",
            "concept",
            "bank_deposit_date",
            "total_amount",
            "cat_moneda_sat_id",
            "reference_bankfeed",
        ]
        for validation in validations:
            if not payment.get(validation):
                return {
                    "error": f"The field {validation} is missing at the "
                    f"payment with id {payment.get('id')}"
                }
        return True
        
    def get_list_subsidiaries_names(self, args, kwargs) -> List[str]:
        try:
            query = (
                select(
                    Subsidiaries.name.label("subsidiary_name"),
                    Subsidiaries.subsidiary_id,
                    SubsidiaryCompanies.company_id,
                )
                .join(Subsidiaries, SubsidiaryCompanies.subsidiary_id == Subsidiaries.subsidiary_id)
                .where(Subsidiaries.object_status_id == Generico.ACTIVO.value)
                .order_by(Subsidiaries.name.asc())
            )

            all_subsidiaries = self.session_manager.session.exec(query).all()
            return all_subsidiaries

        except Exception as e:
            self.logger.error(
                f"\nError at get_list_subsidiaries_names: {str(e)}\n"
            )
            return {"error": str(e)}
        
    def payment_subquery_statement(self, showTrasfers):
        creado_status = PagosCopan.CREADO.value
        object_payment = aliased(ObjectStatus, name="object_payment")
        cat_payment = aliased(CatStatus, name="cat_payment")

        payment_status_stmt = (
            select(
                Payment.bank_deposit_id,
                func.string_agg(
                    func.distinct(
                        cat_payment.name), ','
                    ).label("all_payment_statuses"
                ),
            )
            .select_from(Payment)
            .join(
                object_payment,
                object_payment.object_status_id == Payment.object_status_id,
            )
            .join(
                cat_payment,
                cat_payment.cat_status_id == object_payment.cat_status_id
            )
        )
        
        if not showTrasfers:
            payment_status_stmt = payment_status_stmt.where(
                Payment.object_status_id == creado_status
            )
        
        return (
            payment_status_stmt
            .group_by(Payment.bank_deposit_id)
            .subquery()
        )
    
    def bank_deposit_query(self, showTrasfers):

        payment_status_subq = self.payment_subquery_statement(showTrasfers)

        query_origin = (
            select(
                BankDeposit.bank_deposit_id.label("id"),
                BankDeposit.bankfeed_payment_id,
                BankDeposit.cat_banking_institution_id,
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
                BankDeposit.bank_deposit_id_origin,
                CatMonedaSat.short_name.label("cat_moneda_sat_name"),
                Company.society.label("company_name"),
                CatBankingInstitution.short_name.label(
                    "cat_banking_institution_name"
                ),
                Subsidiaries.name.label("sucursal"),
                Subsidiaries.subsidiary_id,
                CatStatus.name.label("bank_deposit_status"),
                payment_status_subq.c.all_payment_statuses.label(
                    "payment_status"
                ),
                Customers.short_name.label("customer_short_name"),
                Customers.name.label("customer_name")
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
            .join(
                CatStatus, 
                ObjectStatus.cat_status_id == CatStatus.cat_status_id
            )
            .join(
                Customers, 
                BankDeposit.customer_id == Customers.customer_id, 
                isouter=True
            )
        )

        if showTrasfers:
            query_origin = query_origin.outerjoin(
                payment_status_subq,
                payment_status_subq.c.bank_deposit_id == BankDeposit.bank_deposit_id
            )
        else:
            query_origin = query_origin.join(
                payment_status_subq,
                payment_status_subq.c.bank_deposit_id == BankDeposit.bank_deposit_id
            )

        return (query_origin.order_by(BankDeposit.bank_deposit_date.desc(),
            BankDeposit.reference_bankfeed.asc())
            .distinct()
        )
    
    def _apply_date_filter(self, query, filters):
        if not filters.date_init:
            return query
        
        tz_expr = func.timezone(
            "UTC",
            BankDeposit.bank_deposit_date.op("AT TIME ZONE")(
                "America/Mexico_City"
            ),
        )
        
        if filters.date_end:
            return query.where(tz_expr.between(filters.date_init, filters.date_end))
        else:
            return query.where(tz_expr >= filters.date_init)
    
    def _apply_amount_filter(self, query, filters):
        if not (filters.amount_init or filters.amount_init == "0" or filters.amount_end):
            return query
        
        amount_init = (
            Decimal(filters.amount_init) 
            if filters.amount_init 
            else Decimal(0)
        )
        
        if filters.amount_end:
            amount_end = Decimal(filters.amount_end)
            return query.where(
                BankDeposit.total_amount.between(amount_init, amount_end)
            )
        else:
            return query.where(BankDeposit.total_amount >= amount_init)
    
    def _apply_subsidiary_filter(self, query, filters):
        nacional = SubsidiariesConstants.NACIONAL.value
        
        try:
            if filters.name and int(filters.name):
                return query.where(Subsidiaries.subsidiary_id != nacional)
            else:
                return query.where(Subsidiaries.subsidiary_id == nacional)
        except (ValueError, TypeError):
            return query.where(Subsidiaries.subsidiary_id == nacional)

    def bank_deposit_query_filter(self, query, filters):
        if filters.subsidiary_ids:
            query = query.where(
                Subsidiaries.subsidiary_id.in_(filters.subsidiary_ids)
            )
        
        query = self._apply_date_filter(query, filters)
        query = self._apply_amount_filter(query, filters)
        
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
        query = self._apply_subsidiary_filter(query, filters)
        
        return query, subquery
    
    def bank_deposit_query_count(self, subquery):
        nacional = SubsidiariesConstants.NACIONAL.value

        count_query = select(
            case(
                (
                    subquery.c.subsidiary_id
                    == nacional,
                    literal("Nacional"),
                ),
                else_=literal("Local"),
            ).label("status"),
            func.count().label("count"),
        ).group_by(
            case(
                (
                    subquery.c.subsidiary_id
                    == nacional,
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
            {"status": "Nacional", "count": result_dict.get("Nacional", 0)},
            {"status": "Local", "count": result_dict.get("Local", 0)},
        ]

        count_subquery = count_query.subquery()

        total_count_query = select(
            func.sum(count_subquery.c.count).label("total_count")
        )
        total_count = self.session_manager.session.execute(
            total_count_query
        ).scalar()

        return results, total_count

    def get_list_corporate_payments(self, filters, kwargs):
        try:

            showTrasfers = bool(filters.object_status_ids)
            creado_status = PagosCopan.CREADO.value

            if showTrasfers:
                object_status_ids = filters.object_status_ids
            else:
                object_status_ids = [creado_status]

            query_origin = self.bank_deposit_query(showTrasfers)

            query = query_origin.where(
                and_(
                    BankDeposit.object_status_id.in_(object_status_ids),
                    BankDeposit.bank_deposit_id_origin.is_(None)
                )
            )

            query, subquery = self.bank_deposit_query_filter(query, filters)

            results, total_count = self.bank_deposit_query_count(subquery)

            pagination = PaginationTest(
                session=self.session_manager.session,
                query=query,
                page=int(filters.page),
                per_page=int(filters.max_rows),
            )

            payments = [item._asdict() for item in pagination.items]

            children_by_parent = None
            if showTrasfers:
                parent_ids = [row.id for row in pagination.items]
    
                children_query = query_origin.where(
                    BankDeposit.bank_deposit_id_origin.in_(parent_ids)
                )
    
                children_results = self.session_manager.session.execute(
                    children_query
                ).fetchall()
    
                children_by_parent = defaultdict(list)
                for row in children_results:
                    children_by_parent[str(row.bank_deposit_id_origin)].append(
                        row
                    )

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
                "childs": children_by_parent,
            }
        except Exception as e:
            self.logger.error(
                f"\nError at get_list_corporate_items: {str(e)}\n"
            )
            return {"error": str(e)}
        
    def get_associated_payments(self, id, kwargs):
        try:
            object_bank = aliased(ObjectStatus)
            cat_bank = aliased(CatStatus)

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
                    cat_bank.name.label("bank_deposit_status"),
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
                )
                .join(Company, BankDeposit.company_id == Company.company_id)
                .join(
                    object_bank,
                    BankDeposit.object_status_id == object_bank.object_status_id
                )
                .join(
                    cat_bank,
                    object_bank.cat_status_id == cat_bank.cat_status_id
                )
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
                .join(
                    CatStatus,
                    ObjectStatus.cat_status_id == CatStatus.cat_status_id
                )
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
            self.logger.error(
                f"\nError at get_associated_payments: {str(e)}\n"
            )
            return {"error": str(e)}
        
    def debug_payment(self, bank_deposit_id, kwargs):
        try:
            with self.session_manager.session.begin():

                if bank_deposit_id is None:
                    return {"error": "The payment id is missing"}

                found_bank_deposit = (
                    self.session_manager.session.query(BankDeposit)
                    .filter(BankDeposit.bank_deposit_id == bank_deposit_id)
                    .first()
                )

                if found_bank_deposit is None:
                    return {
                        "error": f"BankDeposit not found with id: {bank_deposit_id}"
                    }

                DEPURADO_object_status_id = PagosCopan.DEPURADO.value
                CANCELADO_object_status_id = PagosCopan.CANCELADO.value
                CREADO_object_status_id = PagosCopan.CREADO.value

                found_bank_deposit.object_status_id = (
                    DEPURADO_object_status_id
                    if str(found_bank_deposit.object_status_id) != DEPURADO_object_status_id
                    else CREADO_object_status_id
                )
                bank_deposit_status = str(found_bank_deposit.object_status_id)
                found_bank_deposit.updated_by = kwargs.get("email", "")
                found_bank_deposit.updated_at = pendulum.now(TZ)

                self.session_manager.session.add(found_bank_deposit)

                found_payment = (
                    self.session_manager.session.query(Payment)
                    .filter(Payment.bank_deposit_id == bank_deposit_id)
                    .first()
                )
                if found_payment:
                    found_payment.object_status_id = (
                        CREADO_object_status_id
                        if bank_deposit_status == CREADO_object_status_id
                        else CANCELADO_object_status_id
                    )
                    found_payment.updated_by = kwargs.get("email", "")
                    found_payment.updated_at = pendulum.now(TZ)

                    self.session_manager.session.add(found_payment)

                bankDepositOut = {
                    "bank_deposit_id": bank_deposit_id,
                    "total_amount": "",
                    "object_status_id": bank_deposit_status,
                    "subsidiary_id": found_bank_deposit.subsidiary_id
                }
            return {"bank_deposit": bankDepositOut}

        except Exception as e:
            self.logger.error(f"\nError at split_payment: {str(e)}\n")
            return {"error": str(e)}

    def get_bank_deposit(self, bank_deposit_id):
        bank_deposit = (
            self.session_manager.session.query(BankDeposit)
            .filter(
                BankDeposit.bank_deposit_id == bank_deposit_id
            ).first()
        )

        return bank_deposit

    def edit_transfer_origin(self, payments, kwargs):
        try:
            new_origin_payment = payments[0]
            email = kwargs.get("email", "")
            eventOut = Events.TRANSFER_UPDATED.value

            created_state = PagosCopan.CREADO.value

            new_total_amount = new_origin_payment.get("total_amount", 0)

            totally_transfered_payment = self.get_bank_deposit(new_origin_payment.get("id"))

            if totally_transfered_payment is None:
                return {"error": "BankDeposit not found"}

            subsidiary_id = totally_transfered_payment.subsidiary_id

            original_origin_payment = (
                self.session_manager.session.query(BankDeposit)
                .filter(
                    and_(
                        BankDeposit.bank_deposit_id_origin
                        == new_origin_payment.get("id"),
                        BankDeposit.subsidiary_id 
                        == BankDeposit.subsidiary_id_origin,
                    )
                )
                .first()
            )

            new_bank_deposits = []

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
                request_id = kwargs.get("request_id")
                msg = (
                    f"request_id: {request_id} - "
                    f"Revert to BK origin and Delete bank_deposit copy origin"
                    f"with UUID: {deposit_id}"
                )
                logger.info(msg)
                if payment_related:
                    external_id = original_origin_payment.external_id
                    self.session_manager.session.delete(
                        original_origin_payment
                    )
                    self.session_manager.session.delete(payment_related)
                eventOut = Events.TRANSFER_DELETED.value
                deposit_id = external_id
            elif new_total_amount > 0 and original_origin_payment is None:
                logger.info(
                    f"request_id: {kwargs.get('request_id')}"
                    f" - new Amount to apply pending"
                )
                new_bank_deposit = totally_transfered_payment.dict()

                new_bank_deposit["bank_deposit_id"] = uuid7()
                new_bank_deposit["total_amount"] = new_total_amount
                new_bank_deposit["company_id_origin"] = new_bank_deposit.get(
                    "company_id"
                )
                new_bank_deposit["subsidiary_id_origin"] = (
                    new_bank_deposit.get("subsidiary_id")
                )
                new_bank_deposit["bank_deposit_id_origin"] = (
                    new_origin_payment.get( "id" )
                )
                new_bank_deposit["external_id"] = None

                if str(new_bank_deposit.get("subsidiary_id")) == SubsidiariesConstants.NACIONAL.value:
                    eventOut = Events.TRANSFER_NATIONAL_CREATED.value
                else:
                    eventOut = Events.TRANSFER_LOCAL_CREATED.value
                new_bank_deposits.append(new_bank_deposit)

            elif original_origin_payment is not None:
                if new_total_amount == 0:
                    logger.info(
                        f"request_id: {kwargs.get('request_id')} - "
                        f"Deleting BK copy origin with UUID: {deposit_id}"
                    )
                    external_id = getattr(original_origin_payment, "external_id", None)
                    self.session_manager.session.delete(
                        original_origin_payment
                    )
                    if payment_related:
                        self.session_manager.session.delete(payment_related)
                    eventOut = Events.TRANSFER_DELETED.value
                    deposit_id = external_id
                elif (
                    new_total_amount != 
                    original_origin_payment.total_amount.normalize()
                ):
                    original_origin_payment.total_amount = new_total_amount
                    original_origin_payment.updated_at = pendulum.now(TZ)
                    original_origin_payment.updated_by = email
                    original_origin_payment.object_status_id = created_state
                    self.session_manager.session.add(original_origin_payment)

                    if payment_related is not None:
                        payment_related.total_amount = new_total_amount
                        payment_related.subtotal_amount = new_total_amount
                        payment_related.balance = new_total_amount
                        payment_related.updated_at = pendulum.now(TZ)
                        payment_related.updated_by = email
                        payment_related.object_status_id = created_state
                        self.session_manager.session.add(payment_related)
            
            result_data = {
                "bank_deposit": {
                    "bank_deposit_id": deposit_id,
                    "total_amount": str(new_total_amount),
                    "object_status_id": created_state,
                    "subsidiary_id": subsidiary_id
                }
            }

            logger.info(
                f"request_id: {kwargs.get('request_id')} -"
                f" Finish update bank deposit in repository"
            )
            new_bank_deposits = (
                new_bank_deposits if bool(new_bank_deposits) else None
            )

            return (new_bank_deposits, result_data, eventOut)

        except Exception as e:
            self.logger.error(
                f"\nError at update bank deposit with pending amount: {str(e)}\n"
            )
            return (None, {"error": str(e)}, None)
    
    def _handle_payment_deletion(self, payment_id, foundBankDeposit, foundPayment, kwargs):
        logger.info(
            f"request_id: {kwargs.get('request_id')} - "
            f"Deleting bank_deposit with UUID: {payment_id}"
        )
        if foundBankDeposit:
            self.session_manager.session.delete(foundBankDeposit)
            if foundPayment:
                self.session_manager.session.delete(foundPayment)
            return True
        else:
            return {"error": f"Paymment with {payment_id} not found"}
    
    def _update_bank_deposit_attributes(self, foundBankDeposit, payment, email, total_amount, created_state):
        customer_id = payment.get("customer_id", None)
        objectStatus = (
            PagosCopan.ASOCIADO.value
            if customer_id
            else created_state
        )
        setattr(foundBankDeposit, "updated_at", pendulum.now(TZ))
        setattr(foundBankDeposit, "updated_by", email)
        setattr(foundBankDeposit, "object_status_id", objectStatus)
        setattr(foundBankDeposit, "total_amount", total_amount)
        setattr(foundBankDeposit, "customer_id", customer_id)
        setattr(
            foundBankDeposit,
            "cat_formapago_sat_id",
            payment.get("cat_formapago_sat_id", None),
        )
        self.session_manager.session.add(foundBankDeposit)
    
    def _calculate_tax_amounts(self, payment, foundPayment, total):
        cat_tax_id = payment.get("cat_tax_id", foundPayment.cat_tax_id)
        if cat_tax_id:
            tax_repository = CatTaxesRepository(self.session_manager)
            tax = tax_repository.get_cat_taxes(cat_tax_id)
            _subtotal_amount = total / (1 + Decimal(tax.tax_number))
            subtotal_amount = round(_subtotal_amount, 2)
            _tax_amount = total - subtotal_amount
            tax_amount = round(_tax_amount, 2)
            return subtotal_amount, tax_amount
        return None, None
    
    def _update_payment_attributes(self, foundPayment, payment, email, created_state):
        customer_id = payment.get("customer_id", None)
        objectStatusPayment = (
            PagosCopan.SIN_APLICAR.value
            if customer_id
            else created_state
        )

        external_id = getattr(foundPayment, "external_id", None) if customer_id else None
        
        attrs_to_set = {
            "updated_at": pendulum.now(TZ),
            "updated_by": email,
            "object_status_id": objectStatusPayment,
            "total_amount": payment.get("total_amount"),
            "balance": payment.get("total_amount"),
            "subtotal_amount": payment.get("total_amount"),
            "customer_id": payment.get("customer_id", None),
            "cat_tax_id": payment.get("cat_tax_id", None),
            "tax_amount": 0,
            "cat_formapago_sat_id": payment.get("cat_formapago_sat_id", None),
            "cat_concept_payment_id": payment.get("cat_concept_payment_id", None),
            "external_id": external_id,
        }
        
        for attr, value in attrs_to_set.items():
            setattr(foundPayment, attr, value)
        
        if customer_id:
            total = payment.get("total_amount")
            subtotal_amount, tax_amount = self._calculate_tax_amounts(payment, foundPayment, total)
            if subtotal_amount is not None:
                setattr(foundPayment, "subtotal_amount", subtotal_amount)
                setattr(foundPayment, "tax_amount", tax_amount)
        
        self.session_manager.session.add(foundPayment)
    
    def _create_new_bank_deposit(self, payment, payment_id):
        new_bank_deposit = payment.copy()
        new_bank_deposit["bank_deposit_id"] = payment_id
        new_bank_deposit.pop("id", None)
        
        if new_bank_deposit.get("subsidiary_id") == SubsidiariesConstants.NACIONAL.value:
            eventOut = Events.TRANSFER_NATIONAL_CREATED.value
        else:
            eventOut = Events.TRANSFER_LOCAL_CREATED.value
        
        return new_bank_deposit, eventOut
    
    def _process_single_payment(self, payment, email, created_state, kwargs):
        payment_id = payment["id"]
        total_amount = payment.get("total_amount", 0)
        payment["total_amount"] = total_amount
        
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
        
        if payment.get("deleted", False) or Decimal(total_amount) == 0:
            external_id = getattr(foundBankDeposit, "external_id", None)
            deletion_result = self._handle_payment_deletion(
                payment_id, foundBankDeposit, foundPayment, kwargs
            )
            if isinstance(deletion_result, dict):
                return None, None, deletion_result
            payment_id = external_id
            return payment_id, total_amount, Events.TRANSFER_DELETED.value
        
        if not payment_id:
            return None, None, {"error": "Bank Deposit ID not provided"}
        
        if foundBankDeposit:
            self._update_bank_deposit_attributes(
                foundBankDeposit, payment, email, total_amount, created_state
            )
            
            if foundPayment:
                self._update_payment_attributes(
                    foundPayment, payment, email, created_state
                )
            
            return payment_id, total_amount, Events.TRANSFER_UPDATED.value
        else:
            new_bank_deposit, eventOut = self._create_new_bank_deposit(payment, payment_id)
            return payment_id, total_amount, (new_bank_deposit, eventOut)

    def edit_transfer(self, new_payments, kwargs):
        try:
            email = kwargs.get("email", "")
            eventOut = Events.TRANSFER_UPDATED.value
            created_state = PagosCopan.CREADO.value
            
            new_bank_deposits = []
            payment_id = None
            total_amount = 0
            
            for payment in new_payments:
                subsidiary_id = payment.get("subsidiary_id")

                result_payment_id, result_total_amount, result = self._process_single_payment(
                    payment, email, created_state, kwargs
                )
                
                if isinstance(result, dict) and "error" in result:
                    return result
                
                payment_id = result_payment_id
                total_amount = result_total_amount
                
                if isinstance(result, tuple):
                    new_bank_deposit, eventOut = result
                    new_bank_deposits.append(new_bank_deposit)
                elif result == Events.TRANSFER_DELETED.value:
                    eventOut = result
                    continue
                else:
                    eventOut = result
            
            self.session_manager.session.commit()
            
            logger.info(
                f"request_id: {kwargs.get('request_id')} -"
                f" Finish update bank deposit in repository"
            )
            
            new_bank_deposits = new_bank_deposits if bool(new_bank_deposits) else None
            
            result_data = {
                "bank_deposit": {
                    "bank_deposit_id": payment_id,
                    "total_amount": str(total_amount),
                    "object_status_id": created_state,
                    "subsidiary_id": subsidiary_id
                }
            }
            
            return (new_bank_deposits, result_data, eventOut)
            
        except Exception as e:
            self.logger.error(
                f"\nError at update bank deposit transfer: {str(e)}\n"
            )
            return {"error": str(e)}
        
    def update_status_origin(self, payments, kwargs):
        transferido = PagosCopan.TOTALMENTE_TRANSFERIDO.value
        asociado_otra_estacion = PagosCopan.ASOCIADO_EN_OTRA_ESTACION.value

        bank_deposit_origin_id = payments[0].get("id")
        new_status = payments[0].get("object_status_id", transferido)
        foundBankDeposit = (
            self.session_manager.session.query(BankDeposit)
            .filter(BankDeposit.bank_deposit_id == bank_deposit_origin_id)
            .one_or_none()
        )
        foundPayment = None
        if foundBankDeposit:
            setattr(foundBankDeposit, "updated_at", pendulum.now(TZ))
            setattr(
                foundBankDeposit, "updated_by", kwargs.get("email", "")
            )
            setattr(
                foundBankDeposit,
                "object_status_id",
                new_status,
            )
            foundPayment = (
                self.session_manager.session.query(Payment)
                .filter(
                    Payment.bank_deposit_id 
                    == foundBankDeposit.bank_deposit_id
                )
                .one_or_none()
            )
            if foundPayment:
                payment_status = asociado_otra_estacion if new_status == transferido else new_status
                setattr(foundPayment, "updated_at", pendulum.now(TZ))
                setattr(
                    foundPayment, "updated_by", kwargs.get("email", "")
                )
                setattr(
                    foundPayment,
                    "object_status_id",
                    payment_status,
                )
            self.session_manager.session.add(foundBankDeposit)
            if foundPayment:
                self.session_manager.session.add(foundPayment)
            self.session_manager.session.commit()
            logger.info("Bank_deposit updated correctly and set array payment")

            result_data = {
                "bank_deposit": {
                    "bank_deposit_id": bank_deposit_origin_id,
                    "total_amount": str(foundBankDeposit.total_amount),
                    "object_status_id": new_status,
                    "subsidiary_id": foundBankDeposit.subsidiary_id
                }
            }
        
            return result_data
        return {
            "error": f"Payment with {bank_deposit_origin_id} not found"
        }
             
    def payment_transfer(self, payments_to_update, kwargs):
        try:
            payment_data = []
            bank_deposit_origin_id = payments_to_update[0].get("id")

            foundBankDeposit = (
                self.session_manager.session.query(BankDeposit)
                .filter(BankDeposit.bank_deposit_id == bank_deposit_origin_id)
                .one_or_none()
            )

            for payment in payments_to_update:
                if self.is_valid_bank_deposit(payment) != True:
                    return self.is_valid_bank_deposit(payment)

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
                        "error": f"Company ID for subsidiary "
                            f"{payment['sucursal_destino']} not found"
                    }
                new_payment_company_id = new_payment_company_id[0]

                new_payment = {
                    "bank_deposit_id": uuid7(),
                    "bank_account": payment.get("bank_account", None),
                    "bank_deposit_date": payment.get(
                        "bank_deposit_date", None
                    ),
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
                    "cat_moneda_sat_id": payment.get(
                        "cat_moneda_sat_id", None
                    ),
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
                    "object_status_id": None,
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
                        pendulum.now(TZ) 
                        if payment.get("customer_id")
                        else None
                    ),
                    "company_id_origin": foundBankDeposit.company_id,
                    "subsidiary_id_origin": foundBankDeposit.subsidiary_id,
                    "bank_deposit_id_origin": foundBankDeposit.bank_deposit_id,
                }

                payment_data.append(new_payment)

            return payment_data
        except Exception as e:
            self.logger.error(f"\nError at update_payments: {str(e)}\n")
            return {"error": str(e)}

    def associate_customer(self, payment, kwargs):
        customer_id = payment.get("customer_id", None)
        bank_deposit_id = payment.get("bank_deposit_id", None)
        external_id = self.get_payment_by_bank_deposit_id(bank_deposit_id).get("external_id", None)
        if customer_id:
            event = Events.TRANSFER_ASSOCIATE_CUSTOMER.value
        else:
            event = Events.TRANSFER_DESASSOCIATE_CUSTOMER.value
        
        data_out = (
            {"payment": [{"customer_id": customer_id, "bank_deposit_id": bank_deposit_id}]}
        )

        return event, data_out, external_id
    
    def get_data_payment(self, id, kwargs):
        return self.get_payment_by_bank_deposit_id(id)
        
    def get_payment_by_bank_deposit_id(self, bank_deposit_id):
        try:
            payment = (
                self.session_manager.session.query(Payment)
                .filter(Payment.bank_deposit_id == bank_deposit_id)
                .one_or_none()
            )

            if payment is None:
                return []

            data_dict = {c.name: getattr(payment, c.name) for c in payment.__table__.columns}

            return data_dict
        except Exception as e:
            self.logger.error(
                f"\nError at get_payment_by_bank_deposit_id: {str(e)}\n"
            )
            return {"error": str(e)}