# from fastapi import Query
from decimal import Decimal
from math import ceil
from typing import List
from result import Ok, Err
import uuid
from sqlmodel import extract, or_, select, func, text, asc, desc, and_
from sqlalchemy.orm import aliased
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.cat_object import CatObjects
from domain.entities.catalogs.subsidiary_companies import SubsidiaryCompanies
from domain.entities.catalogs.cat_type_tax import CatTypeTax
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.catalogs.cat_conversion_type import cat_conversion_type
from domain.entities.catalogs.subsidiary_companies import SubsidiaryCompanies
from domain.entities.companies.subsidiary import Subsidiaries
from domain.entities.contracts.contracts import Contract
from domain.entities.credit.credit import CreditNoteInvoice
from domain.entities.customers.customers import Customers
from domain.entities.customers.customers_integration import CustomersIntegration
from domain.entities.integration.payment_receipt import PaymentReceipt
from domain.entities.invoice.contract_invoice import ContractInvoice
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from domain.entities.invoice.invoice_fix_data import InvoiceFixData
from domain.entities.payments.payments import Payment
from domain.entities.invoice.invoices import Invoices as Invoice
from domain.entities.companies.company import Company
from domain.entities.companies.subsidiary import Subsidiaries
from domain.entities.models import PaymentInvoice
from domain.entities.payments.bank_deposit import BankDeposit
from domain.entities.catalogs.cat_banking_institutions import CatBankingInstitution
from domain.entities.payments.payment_bank_deposit import PaymentBankDeposit
from domain.entities.catalogs.cat_concept_payment import ConceptPayment
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from datetime import datetime
from sqlalchemy import MetaData, Table, alias
from domain.entities.filter import FilterPaymentInvoice
from domain.utils.data_sanitization_utils import formattedStartEndDate
from domain.utils.paginate import paginate
from domain.utils.requests import RequestRPaymentInvoice
import logging
from domain.utils.constants import MAX_ROWS, TZ, WITHOUT_FOLIO, WITHOUT_CONTRACT, SOCIETY_DEFAULT
from sqlalchemy import Boolean
from domain.utils.responses import PaginationTest
from domain.utils.status_enums import Facturas, Generico, Pagos
from domain.utils.response_message import ErrorMessage
from uuid_extensions import uuid7

from domain.strategies.catalogs.cat_formapago_sat_strategy import (
    CatFormaPagoSATStrategy,
)
from domain.strategies.catalogs.cat_moneda_sat_strategy import CatMonedaSATStrategy
from domain.strategies.catalogs.cat_taxes_strategy import CatTaxesStrategy
from domain.strategies.catalogs.object_status_join_strategy import (
    CombinedStatusJoinStrategy,
)
from domain.utils.constants import SCHEMA_BILLING
from domain.utils.query_builder import QueryBuilder, configure_query
import pendulum
import random
from domain.entities.payments.payment_supplement import PaymentSupplement
from domain.entities.payments.payment_supplement_data_banking import PaymentSupplementDataBanking
from domain.entities.payments.payment_supplement_docto_rel import PaymentSupplementDoctoRel
from domain.entities.payments.payment_supplement_fixed_data import PaymentSupplementFixedData
from domain.entities.payments.payment_supplement_group import PaymentSupplementGroup
from domain.entities.payments.payment_supplement_taxes import PaymentSupplementTaxes
from domain.entities.payments.payment_supplement_total_taxes import PaymentSupplementTotalTaxes
from domain.entities.payments.payment_supplement_complement import PaymentSupplementComplement
from domain.utils.status_enums import PaymentSupplementStatus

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
            select(BankDeposit.bank_deposit_id,
                   BankDeposit.reference_bankfeed, 
                   extract("year", BankDeposit.bank_deposit_date).label("year"),
                   Subsidiaries.name)
            .join(SubsidiaryCompanies,
                  and_(
                      SubsidiaryCompanies.company_id == BankDeposit.company_id,
                      SubsidiaryCompanies.subsidiary_id == BankDeposit.subsidiary_id,
                      SubsidiaryCompanies.object_status_id == Generico.ACTIVO.value
                  ))
            .join(Subsidiaries, Subsidiaries.subsidiary_id == SubsidiaryCompanies.subsidiary_id)
            .where(
                and_(
                    BankDeposit.reference_bankfeed == bank_deposit.reference_bankfeed,
                    extract("year", BankDeposit.bank_deposit_date) == bank_deposit.bank_deposit_date.year,
                    BankDeposit.company_id == bank_deposit.company_id,
                    BankDeposit.subsidiary_id == bank_deposit.subsidiary_id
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
                return {"error": f"The field {validation} is missing at the payment with id {payment.get('id')}"}
        return True

    def get_object_status_ids(self):
        status_names = ["DEPURADO", "NO ASOCIADO", "TOTALMENTE TRANSFERIDO", "PARCIALMENTE TRANSFERIDO", "SIN APLICAR"]
        object_name = "PAGOS COPAN"

        status_ids = {}
        for name in status_names:
            status_id = self.session_manager.session.query(CatStatus.cat_status_id).where(CatStatus.name == name).first()
            if status_id is None:
                raise CatStatusNotFoundError(f"{name} cat_status_id not found")
            status_ids[name] = status_id[0]

        object_id = self.session_manager.session.query(CatObjects.cat_object_id).where(CatObjects.name == object_name).first()
        if object_id is None:
            raise CatObjectNotFoundError(f"{object_name} cat_object_id not found")
        object_id = object_id[0]

        object_status_ids = []
        for name in status_names:
            object_status_id = self.session_manager.session.query(ObjectStatus.object_status_id).filter(
                ObjectStatus.cat_object_id == object_id,
                ObjectStatus.cat_status_id == status_ids[name]
            ).first()
            if object_status_id is None:
                raise ObjectStatusNotFoundError(f"{name} object_status_id not found")
            object_status_ids.append(object_status_id[0])

        return object_status_ids

    def get_list_corporate_payments(self, args, kwargs):
        try:
            DEPURADO_object_status_id, NO_ASOCIADO_object_status_id, TOTALMENTE_TRANSFERIDO_object_status_id, PARCIALMENTE_TRANSFERIDO_object_status_id, SIN_APLICAR_object_status_id, *_ = self.get_object_status_ids()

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
                    CatBankingInstitution.short_name.label("cat_banking_institution_name"),
                    Subsidiaries.name.label("sucursal"),
                    Subsidiaries.subsidiary_id
                ).join(
                    Company, BankDeposit.company_id == Company.company_id
                ).join(
                    CatMonedaSat, BankDeposit.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id
                ).join(
                    CatBankingInstitution, BankDeposit.cat_banking_institution_id == CatBankingInstitution.cat_banking_institution_id
                ).join(
                    Subsidiaries, BankDeposit.subsidiary_id == Subsidiaries.subsidiary_id
                ).order_by(Subsidiaries.name.asc())
            ).where(BankDeposit.object_status_id == SIN_APLICAR_object_status_id)

            allPayments = self.session_manager.session.exec(query).all()
            return allPayments
        except Exception as e:
            self.logger.error(f"\nError at get_list_corporate_items: {str(e)}\n")
            return {"error": str(e)}

    def get_all_payments(self, args, kwargs):
        try:
            DEPURADO_object_status_id, NO_ASOCIADO_object_status_id, TOTALMENTE_TRANSFERIDO_object_status_id, PARCIALMENTE_TRANSFERIDO_object_status_id, SIN_APLICAR_object_status_id, *_ = self.get_object_status_ids()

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
                    CatBankingInstitution.short_name.label("cat_banking_institution_name"),
                    Subsidiaries.name.label("sucursal"),
                    Subsidiaries.subsidiary_id
                ).join(
                    Company, BankDeposit.company_id == Company.company_id
                ).join(
                    CatMonedaSat, BankDeposit.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id
                ).join(
                    CatBankingInstitution, BankDeposit.cat_banking_institution_id == CatBankingInstitution.cat_banking_institution_id
                ).join(
                    Subsidiaries, BankDeposit.subsidiary_id == Subsidiaries.subsidiary_id
                ).filter(
                    BankDeposit.object_status_id.in_([
                        NO_ASOCIADO_object_status_id, 
                        TOTALMENTE_TRANSFERIDO_object_status_id, 
                        PARCIALMENTE_TRANSFERIDO_object_status_id, 
                        SIN_APLICAR_object_status_id, 
                        DEPURADO_object_status_id
                    ])
                ).order_by(Subsidiaries.name.asc())
            )
            allPayments = self.session_manager.session.exec(query).all()

            allNewPayments = []

            for payment in allPayments:
                payment_dict = payment._asdict()
                if payment.object_status_id == NO_ASOCIADO_object_status_id:
                    payment_dict["payment_status"] = "NO ASOCIADO"
                    allNewPayments.append(payment_dict)
                elif payment.object_status_id == TOTALMENTE_TRANSFERIDO_object_status_id:
                    payment_dict["payment_status"] = "TOTALMENTE TRANSFERIDO"
                    allNewPayments.append(payment_dict)
                elif payment.object_status_id == PARCIALMENTE_TRANSFERIDO_object_status_id:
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
            query = (
                select(
                    Subsidiaries.name.label("subsidiary_name"),
                    Subsidiaries.subsidiary_id,
                ).order_by(Subsidiaries.name.asc())
            )
            allSubsidiaries = self.session_manager.session.exec(query).all()
            return allSubsidiaries
        except Exception as e:
            self.logger.error(f"\nError at get_list_subsidiaries_names: {str(e)}\n")
            return {"error": str(e)}
    
    def update_payments(self, payments_to_update, kwargs):
        try:
            DEPURADO_object_status_id, NO_ASOCIADO_object_status_id, TOTALMENTE_TRANSFERIDO_object_status_id, PARCIALMENTE_TRANSFERIDO_object_status_id, SIN_APLICAR_object_status_id, *_ = self.get_object_status_ids()

            origin_payment_object_status_id = TOTALMENTE_TRANSFERIDO_object_status_id

            new_payment_object_status_id = NO_ASOCIADO_object_status_id

            for payment in payments_to_update:
                if(self.is_valid_bank_deposit(payment) != True):
                    return self.is_valid_bank_deposit(payment)
                payment_id = payment["id"]
                if payment_id:
                    foundPayment = self.session_manager.session.query(BankDeposit).filter(BankDeposit.bank_deposit_id == payment_id).one_or_none()
                    if(foundPayment):
                        setattr(foundPayment, "updated_at", pendulum.now(TZ))
                        setattr(foundPayment, "object_status_id", origin_payment_object_status_id)
                        self.session_manager.session.add(foundPayment)

                        new_payment_company_id = self.session_manager.session.query(SubsidiaryCompanies.company_id).filter(SubsidiaryCompanies.subsidiary_id == payment["sucursal_destino"]).first()
                        if new_payment_company_id is None:
                            return {"error": f"Company ID for subsidiary {payment['sucursal_destino']} not found"}
                        new_payment_company_id = new_payment_company_id[0]

                        new_payment = BankDeposit(
                            bank_deposit_id=uuid7(),
                            bank_account=payment.get("bank_account", None),
                            bank_deposit_date=payment.get("bank_deposit_date", None),
                            bank_link=payment.get("bank_link", None),
                            cat_banking_institution_id=payment.get("cat_banking_institution_id", None),
                            cat_banking_institution_name=payment.get("cat_banking_institution_name", None),
                            cat_formapago_sat_id=payment.get("cat_formapago_sat_id", None),
                            cat_moneda_sat_id=payment.get("cat_moneda_sat_id", None),
                            cat_moneda_sat_name=payment.get("cat_moneda_sat_name", None),
                            company_id=new_payment_company_id,
                            concept=payment.get("concept", None),
                            customer_id=payment.get("customer_id", None),
                            customers_reference_key=payment.get("customers_reference_key", None),
                            exchange_type=payment.get("exchange_type", 0),
                            object_status_id=new_payment_object_status_id,
                            reference_bankfeed=payment.get("reference_bankfeed", None),
                            serial_number=payment.get("serial_number", None),
                            subsidiary_id=payment.get("sucursal_destino", None),
                            sucursal=payment.get("sucursal", None),
                            total_amount=payment.get("total_amount", 0),
                            banco_emisor=payment.get("banco_emisor", None),
                            banco_ordenante=payment.get("banco_ordenante", None), 
                            banco_receptor=payment.get("banco_receptor", None), 
                            operation_number=payment.get("operation_number", None), 
                            rfc_emisor=payment.get("rfc_emisor", None),
                            rfc_ordenante=payment.get("rfc_ordenante", None),
                            rfc_receptor=payment.get("rfc_receptor", None),
                            created_at=pendulum.now(TZ),
                            company_id_origin=foundPayment.company_id,
                            subsidiary_id_origin=foundPayment.subsidiary_id,
                            bank_deposit_id_origin=foundPayment.bank_deposit_id,
                        )
                        self.session_manager.session.add(new_payment)

                        self.session_manager.session.commit()
                    else:
                        return {"error": f"Paymment with {payment_id} not found"}
                else:
                    return {"error": "Payment Id not provided"}
            return random.randint(1, 1000)
        except Exception as e:
            self.logger.error(f"\nError at update_payments: {str(e)}\n")
            return {"error": str(e)}

    def split_payment(self, payments, kwargs):
        try:
            with self.session_manager.session.begin():
                DEPURADO_object_status_id, NO_ASOCIADO_object_status_id, TOTALMENTE_TRANSFERIDO_object_status_id, PARCIALMENTE_TRANSFERIDO_object_status_id, SIN_APLICAR_object_status_id, *_ = self.get_object_status_ids()

                origin_payment_object_status_id = TOTALMENTE_TRANSFERIDO_object_status_id

                new_payment_object_status_id = NO_ASOCIADO_object_status_id

                origin_payment, *new_payments = payments

                if new_payments is None:
                    return {"error": "Theres only the original payment"}

                original_origin_payment = self.session_manager.session.query(BankDeposit).filter(
                    BankDeposit.bank_deposit_id == origin_payment["id"]
                ).first()

                if original_origin_payment is None:
                    return {"error": "BankDeposit not found"}

                original_origin_payment.object_status_id = origin_payment_object_status_id
                original_origin_payment.updated_at = pendulum.now(TZ)
                self.session_manager.session.add(original_origin_payment)

                origin_total_amount = origin_payment.get("total_amount") or 0

                if(origin_total_amount > 0):
                    new_origin_payment = BankDeposit(
                        bank_deposit_id=uuid7(),
                        bank_account=origin_payment.get("bank_account", None),
                        bank_deposit_date=origin_payment.get("bank_deposit_date", None),
                        bank_link=origin_payment.get("bank_link", None),
                        cat_banking_institution_id=origin_payment.get("cat_banking_institution_id", None),
                        cat_banking_institution_name=origin_payment.get("cat_banking_institution_name", None),
                        cat_formapago_sat_id=origin_payment.get("cat_formapago_sat_id", None),
                        cat_moneda_sat_id=origin_payment.get("cat_moneda_sat_id", None),
                        cat_moneda_sat_name=origin_payment.get("cat_moneda_sat_name", None),
                        company_id=origin_payment.get("company_id", None),
                        concept=origin_payment.get("concept", None),
                        customer_id=origin_payment.get("customer_id", None),
                        customers_reference_key=origin_payment.get("customers_reference_key", None),
                        exchange_type=origin_payment.get("exchange_type", 0),
                        object_status_id=new_payment_object_status_id,
                        reference_bankfeed=origin_payment.get("reference_bankfeed", None),
                        serial_number=origin_payment.get("serial_number", None),
                        subsidiary_id=origin_payment.get("subsidiary_id", None),
                        sucursal=origin_payment.get("sucursal", None),
                        created_at=pendulum.now(TZ),
                        total_amount=origin_total_amount,
                        company_id_origin=original_origin_payment.company_id,
                        subsidiary_id_origin=original_origin_payment.subsidiary_id,
                        bank_deposit_id_origin=original_origin_payment.bank_deposit_id,
                    )
                    self.session_manager.session.add(new_origin_payment)

                for payment in new_payments:
                    if(self.is_valid_bank_deposit(payment) != True):
                        return self.is_valid_bank_deposit(payment)
                    new_payment_company_id = self.session_manager.session.query(SubsidiaryCompanies.company_id).filter(
                        SubsidiaryCompanies.subsidiary_id == payment["subsidiary_id"]
                    ).first()
                    if new_payment_company_id is None:
                        return {"error": f"Company ID not found for subsidiary_id {payment['subsidiary_id']}"}
                    new_payment_company_id = new_payment_company_id[0]

                    new_payment = BankDeposit(
                        bank_deposit_id=uuid7(),
                        bank_account=payment.get("bank_account", None),
                        bank_deposit_date=payment.get("bank_deposit_date", None),
                        bank_link=payment.get("bank_link", None),
                        cat_banking_institution_id=payment.get("cat_banking_institution_id", None),
                        cat_banking_institution_name=payment.get("cat_banking_institution_name", None),
                        cat_formapago_sat_id=payment.get("cat_formapago_sat_id", None),
                        cat_moneda_sat_id=payment.get("cat_moneda_sat_id", None),
                        cat_moneda_sat_name=payment.get("cat_moneda_sat_name", None),
                        company_id=new_payment_company_id,
                        concept=payment.get("concept", None),
                        customer_id=payment.get("customer_id", None),
                        customers_reference_key=payment.get("customers_reference_key", None),
                        exchange_type=payment.get("exchange_type", 0),
                        object_status_id=new_payment_object_status_id,
                        reference_bankfeed=payment.get("reference_bankfeed", None),
                        serial_number=payment.get("serial_number", None),
                        subsidiary_id=payment.get("subsidiary_id", None),
                        sucursal=payment.get("sucursal", None),
                        total_amount=payment.get("total_amount", 0),
                        created_at=pendulum.now(TZ),
                        company_id_origin=original_origin_payment.company_id,
                        subsidiary_id_origin=original_origin_payment.subsidiary_id,
                        bank_deposit_id_origin=original_origin_payment.bank_deposit_id,
                    )
                    self.session_manager.session.add(new_payment)

            return random.randint(1, 1000)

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
                    CatBankingInstitution.short_name.label("cat_banking_institution_name"),
                    Subsidiaries.name.label("subsidiary_name"),
                    Subsidiaries.subsidiary_id
                )
                .join(Company, BankDeposit.company_id == Company.company_id)
                .join(CatMonedaSat, BankDeposit.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id)
                .join(CatBankingInstitution, BankDeposit.cat_banking_institution_id == CatBankingInstitution.cat_banking_institution_id)
                .join(Subsidiaries, BankDeposit.subsidiary_id == Subsidiaries.subsidiary_id)
                .filter(BankDeposit.bank_deposit_id_origin == id)
            )
            all_associated_payments = query.all()
            return all_associated_payments

        except Exception as e:
            self.logger.error(f"\nError at get_associated_payments: {str(e)}\n")
            return {"error": str(e)}

    def edit_payment(self, payments, kwargs):
        try:
            new_origin_payment, *new_payments = payments

            new_origin_payment["total_amount"] = new_origin_payment.get("total_amount", 0)

            original_origin_payment = self.session_manager.session.query(BankDeposit).filter(
                BankDeposit.bank_deposit_id == new_origin_payment["id"]
            ).first()

            if original_origin_payment is None:
                return {"error": "BankDeposit not found"}

            if(new_origin_payment["total_amount"] != original_origin_payment.total_amount):
                original_origin_payment.total_amount = new_origin_payment["total_amount"]
                original_origin_payment.updated_at = pendulum.now(TZ)
                self.session_manager.session.add(original_origin_payment)

            for payment in new_payments:
                payment_id = payment["id"]
                payment["total_amount"] = payment.get("total_amount", 0)
                if(payment.get("deleted", False)):
                    foundPayment = self.session_manager.session.query(BankDeposit).filter(BankDeposit.bank_deposit_id == payment_id).one_or_none()
                    if(foundPayment):
                        self.session_manager.session.delete(foundPayment)
                    else:
                        return {"error": f"Paymment with {payment_id} not found"}
                    continue
                if payment_id:
                    foundPayment = self.session_manager.session.query(BankDeposit).filter(BankDeposit.bank_deposit_id == payment_id).one_or_none()
                    if(foundPayment):
                        setattr(foundPayment, "updated_at", pendulum.now(TZ))
                        setattr(foundPayment, "total_amount", payment["total_amount"])
                        self.session_manager.session.add(foundPayment)
                    else:
                        return {"error": f"Paymment with {payment_id} not found"}
                else:
                    return {"error": "Payment Id not provided"}
            self.session_manager.session.commit()

            return random.randint(1, 1000)
        except Exception as e:
            self.logger.error(f"\nError at edit_payment: {str(e)}\n")
            return {"error": str(e)}

    def debug_payment(self, payment_id, kwargs):
        try:
            with self.session_manager.session.begin():

                if payment_id is None:
                    return {"error": "The payment id is missing"}

                found_payment = self.session_manager.session.query(BankDeposit).filter(
                    BankDeposit.bank_deposit_id == payment_id
                ).first()

                if found_payment is None:
                    return {"error": f"BankDeposit not found with id: {payment_id}"}

                DEPURADO_object_status_id, *_ = self.get_object_status_ids()

                debugged_payment_object_status_id = DEPURADO_object_status_id

                found_payment.object_status_id = debugged_payment_object_status_id
                found_payment.updated_at = pendulum.now(TZ)
                self.session_manager.session.add(found_payment)

            return random.randint(1, 1000)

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
            payment_table.customer_integration_id == CustomersIntegration.customer_integration_id,
            is_outer=True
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
            func.coalesce(CustomersIntegration.name, customers_table.c.name).label("customer_name"),
            func.coalesce(CustomersIntegration.short_name, customers_table.c.short_name).label("short_name"),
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
                Payment.customer_integration_id.in_(filter_billing.customer_integration_ids)
            )
        elif filter_billing.customers_ids != []:
            query_builder.add_condition(
                and_(
                    Payment.customer_id.in_(filter_billing.customers_ids),
                    Payment.customer_integration_id.is_(None)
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
            Pagos.PARCIALMENTE_APLICADO_COPAN.value
        ]

        if filter_billing.status:
            ObjectsValidate = [
                Pagos.TOTALMENTE_APLICADO_COPAN.value,
                Pagos.PARCIALMENTE_APLICADO_COPAN.value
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
                Pagos.PARCIALMENTE_APLICADO_COPAN.value
            ]

        query = (select(
            Payment.payment_id,
            Payment.customer_id,
            func.coalesce(CustomersIntegration.name, Customers.name).label("customer_name"),
            func.coalesce(CustomersIntegration.short_name, Customers.short_name).label("short_name"),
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
        .join(CustomersIntegration, CustomersIntegration.customer_integration_id == Payment.customer_integration_id, isouter=True)
        .join(Subsidiaries, Subsidiaries.subsidiary_id == Payment.subsidiary_id)
        .join(Company, Company.company_id == Payment.company_id)
        .join(CatTaxes, CatTaxes.cat_tax_id == Payment.cat_tax_id)
        .join(CatFormaPagoSat, CatFormaPagoSat.cat_formapago_sat_id == Payment.cat_formapago_sat_id)
        .join(CatBankingInstitution, CatBankingInstitution.cat_banking_institution_id == Payment.cat_banking_institution_id)
        .join(CatMonedaSat, CatMonedaSat.cat_moneda_sat_id == Payment.cat_moneda_sat_id)
        .join(ObjectStatus, ObjectStatus.object_status_id == Payment.object_status_id)
        .join(CatStatus, CatStatus.cat_status_id == ObjectStatus.cat_status_id)
        .join(ConceptPayment, ConceptPayment.cat_concept_payment_id == Payment.cat_concept_payment_id, isouter=True)
        )

        query = query.where(
            and_(
                Payment.subsidiary_id == filters_payment.subsidiary_id,
                Payment.object_status_id.in_(ObjectsValidate)
            )
        )

        if filters_payment.company_ids != []:
            query = query.where(Payment.company_id.in_(filters_payment.company_ids))

        if filters_payment.reference_bankfeed:
            query = query.where(Payment.reference_bankfeed.like(f"%{filters_payment.reference_bankfeed}%"))

        if (filters_payment.date_init and filters_payment.date_end):
                init, end = formattedStartEndDate(
                    filters_payment.date_init,
                    filters_payment.date_end,
                )
                query = query.where(PaymentInvoice.payment_invoice_relation_date.between(init, end))
        elif filters_payment.date_init:
            init, _ = formattedStartEndDate(filters_payment.date_init, None)
            query = query.where(PaymentInvoice.payment_invoice_relation_date >= init)
        elif filters_payment.date_end:
            _, end = formattedStartEndDate(None, filters_payment.date_end)
            query = query.where(PaymentInvoice.payment_invoice_relation_date <= end)

        if filters_payment.customer_integration_ids != []:
            query = query.where(Payment.customer_integration_id.in_(filters_payment.customer_integration_ids))

        if filters_payment.customers_ids != []:
            query = query.where(
                and_(
                    Payment.customer_id.in_(filters_payment.customers_ids)),
                    Payment.customer_integration_id.is_(None))
        
        if (
            filters_payment.folio_interface_init
            or filters_payment.folio_interface_end
            or filters_payment.folio_invoice_init
            or filters_payment.folio_invoice_end
            or filters_payment.uuid_postmark
        ):
            query = (query
                     .join(Invoice, Invoice.invoice_id == PaymentInvoice.invoice_id)
                     .join(InvoiceFixData, InvoiceFixData.invoice_id == Invoice.invoice_id)
                     .join(ElectronicPostmark, ElectronicPostmark.cfdi_id == Invoice.invoice_id)
                     .distinct()
                    )

            # folio_interface_init, folio_interface_end
            # Se ocupan como Fechas
            if (filters_payment.folio_interface_init and filters_payment.folio_interface_end):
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


            if (filters_payment.folio_invoice_init and filters_payment.folio_invoice_end ):
                query = query.where(
                    Invoice.folio.between(
                        int(filters_payment.folio_invoice_init),
                        int(filters_payment.folio_invoice_end)
                    )
                )
            elif filters_payment.folio_invoice_init:
                query = query.where(Invoice.folio >= int(filters_payment.folio_invoice_init))

            elif filters_payment.folio_invoice_end:
                query = query.where(Invoice.folio <= int(filters_payment.folio_invoice_end))
            
            if filters_payment.uuid_postmark: 
                query = query.where(ElectronicPostmark.cfdi_id == filters_payment.uuid_postmark)

        pagination = PaginationTest(
            session=self.session,
            query=query,
            page=int(filters_payment.page if filters_payment.page else 1),
            per_page=int(filters_payment.max_rows if filters_payment.max_rows else MAX_ROWS),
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
            "data": payments_rows
        }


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


        init, end =  formattedStartEndDate(_filterpaymentinvoice.date_init, _filterpaymentinvoice.date_end)
        date_invoice =""   
        if (_filterpaymentinvoice.date_init and _filterpaymentinvoice.date_end):  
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
            .join(Invoice, and_(
                Invoice.invoice_id == PaymentInvoice.invoice_id,
                text(date_invoice)))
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
                func.coalesce(
                    func.sum(CreditNoteInvoice.total_related)
                ,2)
                .label("amount_credit_note")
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
                func.coalesce(CustomersIntegration.short_name, Customers.short_name).label("short_name"),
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
                    + func.coalesce(stmt_amount_related_invoice.c.financial_expense,0)
                    + func.coalesce(smt_amount_related_credit_notes.c.amount_credit_note,0)
                ).label("amount_related"),
                CatStatus.name.label("invoice_status"),
                func.coalesce(stmt_contract_invoice.c.contract_name, "S/C").label(
                    "contract_name"
                ),
            )
            .select_from(Invoice)
            .join(Company, Invoice.company_id == Company.company_id)
            .join(SubsidiaryCompanies, 
                  and_(SubsidiaryCompanies.company_id == Company.company_id, 
                       SubsidiaryCompanies.subsidiary_id == Invoice.subsidiary_id
                    )
                    , isouter=True)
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
            .join(
                Customers,
                Customers.customer_id == InvoiceFixData.customer_id
            )
            .join(
                CustomersIntegration,
                CustomersIntegration.customer_integration_id == InvoiceFixData.customer_integration_id,
                isouter=True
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
                        SubsidiaryCompanies.company_id == _filterpaymentinvoice.company_id,
                        SubsidiaryCompanies.society == _filterpaymentinvoice.society
                    )
                )
            else: 
                stmt_invoices = stmt_invoices.where(
                    Invoice.company_id == _filterpaymentinvoice.company_id
                )

        if _filterpaymentinvoice.customer_integration_id:
             stmt_invoices = stmt_invoices.where(
                InvoiceFixData.customer_integration_id == _filterpaymentinvoice.customer_integration_id
            )
        elif _filterpaymentinvoice.customer_id:
            stmt_invoices = stmt_invoices.where(
                and_(Invoice.customer_id == _filterpaymentinvoice.customer_id,
                     InvoiceFixData.customer_integration_id.is_(None))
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
            Pagos.PARCIALMENTE_APLICADO_COPAN.value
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
                func.coalesce(CustomersIntegration.short_name, Customers.short_name).label("short_name"),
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
                    ),0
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
            .join(
                Customers, 
                Customers.customer_id == Payment.customer_id
            )
            .join(
                CustomersIntegration,
                CustomersIntegration.customer_integration_id == Payment.customer_integration_id,
                isouter=True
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

            stmt_payments = stmt_payments.where(Payment.company_id == _filterpaymentinvoice.company_id)

        if _filterpaymentinvoice.customer_integration_id:
            stmt_payments = stmt_payments.where(
                Payment.customer_integration_id == _filterpaymentinvoice.customer_integration_id
            )
        elif _filterpaymentinvoice.customer_id:
            stmt_payments = stmt_payments.where(
               and_(Payment.customer_id == _filterpaymentinvoice.customer_id,
                    Payment.customer_integration_id.is_(None)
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
                    func.coalesce(func.sum(CreditNoteInvoice.total_related), 0).label("amount_related")
                )
                .group_by(CreditNoteInvoice.invoice_id)
                .subquery()
            )

            stmt = (
                select(
                    Invoice.invoice_id,
                    func.coalesce(Invoice.total, 0),
                    (
                        func.coalesce(stmt_amount_related_credit_notes.c.amount_related, 0) +
                        (
                            func.coalesce(stmt_amount_related_invoices.c.amount_related, 0)
                            + 
                            func.coalesce(stmt_amount_related_invoices.c.financial_expense, 0)
                        )
                    ),
                ).join(
                    stmt_amount_related_invoices,
                    Invoice.invoice_id == stmt_amount_related_invoices.c.invoice_id,
                    isouter=True
                )
                .join(
                    stmt_amount_related_credit_notes,
                    Invoice.invoice_id == stmt_amount_related_credit_notes.c.invoice_id,
                    isouter=True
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
                    func.coalesce(Payment.total_amount, 0) + func.coalesce(Payment.financial_expense, 0)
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
                PaymentInvoice.payment_invoice_relation_date.label("payment_invoice_relation_date"),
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
                balance = Decimal(result.subtotal_amount) - Decimal(result.total_related)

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
                    func.coalesce(CustomersIntegration.short_name, Customers.short_name).label("short_name"),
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
                    CustomersIntegration.customer_integration_id ==  InvoiceFixData.customer_integration_id, 
                    isouter=True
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
                Invoice.iva_amount_withheld.label("retention"),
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
        query = select(PaymentReceipt.is_available).where(PaymentReceipt.payment_id == payment_id)

        if invoice_id: 
            query = query.where(PaymentReceipt.invoice_id == invoice_id)

        is_available = self.session.exec(query).all()
        if is_available:

            for available in is_available:
                if str(available).lower() == 'false':
                    return False

            return True
        
        else: 
            return True

class PaymentComplementRepository:

    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
        self.logger = logging.getLogger(__name__)

    def get_payments_complement(self, filters):
        try:
            companies = filters.get("companies", None)

            customers = filters.get("customers", None)

            start_date = filters.get("start_date", None)
            end_date = filters.get("end_date", None)

            start_bill_folio = filters.get("start_bill_folio", None)
            end_bill_folio = filters.get("end_bill_folio", None)

            start_rep_folio = filters.get("start_complement_folio", None)
            end_rep_folio = filters.get("end_complement_folio", None)

            currencies = filters.get("currencies", None)

            bill_id = filters.get("bill_id", None)

            complement_id = filters.get("complement_id", None)

            if start_date is not None:
                start_date = datetime.strptime(start_date, "%Y-%m-%dT%H:%M:%S.%fZ").date()

            if end_date is not None:
                end_date = datetime.strptime(end_date, "%Y-%m-%dT%H:%M:%S.%fZ").date()

            if companies is not None and customers is None and start_date is None and end_date is None and start_bill_folio is None and end_bill_folio is None and start_rep_folio is None and end_rep_folio is None and currencies is None and bill_id is None and complement_id is None:
                return []
            
            ElectronicPostmarkInvoice = aliased(ElectronicPostmark)

            query = (
                select(
                    PaymentSupplement.payment_supplement_id.label("id"),
                    PaymentSupplement.payment_currency,
                    PaymentSupplement.folio,
                    PaymentSupplement.created_at,
                    PaymentSupplementFixedData.pago_fecha_pago,
                    PaymentSupplementFixedData.formatted_folio.label("folio_rep"),
                    Company.name.label("company"),
                    Customers.long_name.label("customer"),
                    CatStatus.name.label("status"),
                    Subsidiaries.name.label("subsidiary_name"),
                    ElectronicPostmark.electronic_postmark_id,
                    ElectronicPostmark.tracking_folio.label("complement_if_folio"),
                    ElectronicPostmark.uuid_postmark.label("complement_uuid_sat"),
                    ElectronicPostmarkInvoice.uuid_postmark.label("bill_uuid_sat"),
                    InvoiceFixData.formatted_folio.label("bill_if_folio"),
                ).join(
                    Subsidiaries, Subsidiaries.subsidiary_id == PaymentSupplement.subsidiary_id, isouter=True
                ).join(
                    PaymentSupplementFixedData, PaymentSupplementFixedData.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter=True
                ).join(
                    Company, PaymentSupplementFixedData.company_id == Company.company_id, isouter=True
                ).join(
                    Customers, PaymentSupplementFixedData.customer_id == Customers.customer_id, isouter=True
                ).join(
                    ObjectStatus, ObjectStatus.object_status_id == PaymentSupplement.object_status_id, isouter=True
                ).join(
                    CatStatus, CatStatus.cat_status_id == ObjectStatus.cat_status_id, isouter=True
                ).join(
                    PaymentSupplementDoctoRel, PaymentSupplementDoctoRel.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter=True
                ).join(
                    Invoice, PaymentSupplementDoctoRel.invoice_id == Invoice.invoice_id, isouter=True
                ).join(
                    InvoiceFixData, Invoice.invoice_id == InvoiceFixData.invoice_id, isouter=True
                ).join(
                    ElectronicPostmark, ElectronicPostmark.cfdi_id == PaymentSupplement.payment_supplement_id, isouter=True
                ).join(
                    ElectronicPostmarkInvoice, ElectronicPostmarkInvoice.cfdi_id == Invoice.invoice_id, isouter=True
                ).distinct(
                    PaymentSupplement.payment_supplement_id
                ).order_by(
                    PaymentSupplement.payment_supplement_id,
                    PaymentSupplement.created_at.asc()
                )
            )

            if companies is not None:
                query = query.where(PaymentSupplementFixedData.company_id.in_(companies))

            if customers is not None:
                query = query.where(PaymentSupplementFixedData.customer_id.in_(customers))

            if start_date is not None and end_date is not None:
                query = query.where(PaymentSupplementFixedData.pago_fecha_pago.between(start_date, end_date))

            if start_date is not None and end_date is None:
                query = query.where(PaymentSupplementFixedData.pago_fecha_pago >= start_date)

            if start_bill_folio is not None and end_bill_folio is not None:
                query = query.where(PaymentSupplement.folio.between(start_bill_folio, end_bill_folio))

            if currencies is not None:
                query = query.where(PaymentSupplement.payment_currency.in_(currencies))

            if bill_id is not None:
                query = query.where(PaymentSupplement.payment_id == bill_id)

            if complement_id is not None:
                query = query.where(PaymentSupplement.payment_supplement_id == complement_id)

            filteredPaymentSupplements = self.session_manager.session.exec(query).all()
            return filteredPaymentSupplements
        except Exception as e:
            self.logger.error(f"\nError at get_payments_complement: {str(e)}\n")
            return {"error": str(e)}

    def get_pue_invoices(self, filters):
        try:
            PUE_cat_metodopago_sat_id = self.session_manager.session.query(CatMetodoPagoSat.cat_metodopago_sat_id).where(CatMetodoPagoSat.short_name == "PUE").first()
            if PUE_cat_metodopago_sat_id is None:
                raise Exception("PUE cat_metodopago_sat_id not found")
            PUE_cat_metodopago_sat_id = PUE_cat_metodopago_sat_id[0]

            PENDIENTE_DE_PAGO_object_status_id = Facturas.PENDIENTE_DE_PAGO.value
            PARCIALMENTE_PAGADA_object_status_id = Facturas.PAGADA_PARCIALMENTE.value
            PAGADA_object_status_id = Facturas.PAGADA.value

            status = [
                PENDIENTE_DE_PAGO_object_status_id,
                PARCIALMENTE_PAGADA_object_status_id,
                PAGADA_object_status_id
            ]

            company = filters.get("company", None)

            customer = filters.get("customer", None)

            start_date = filters.get("start_date", None)

            end_date = filters.get("end_date", None)

            if start_date is not None:
                start_date = datetime.strptime(start_date, "%Y-%m-%dT%H:%M:%S.%fZ").date()

            if end_date is not None:
                end_date = datetime.strptime(end_date, "%Y-%m-%dT%H:%M:%S.%fZ").date()

            query = (
                select(
                    Invoice.date_invoice,
                    Invoice.invoice_id.label("id"),
                    InvoiceFixData.formatted_folio.label("folio"),
                    CatMetodoPagoSat.short_name.label("metodo_pago"),
                    Customers.long_name.label("customer"),
                    Customers.short_name.label("customer_id"),
                    Customers.rfc,
                    Company.name.label("company"),
                    CatStatus.name.label("status"),
                ).join(
                    CatMetodoPagoSat, Invoice.cat_metodopago_sat_id == CatMetodoPagoSat.cat_metodopago_sat_id, isouter=True
                ).join(
                    Customers, Invoice.customer_id == Customers.customer_id, isouter=True
                ).join(
                    Company, Invoice.company_id == Company.company_id, isouter=True
                ).join(
                    InvoiceFixData, Invoice.invoice_id == InvoiceFixData.invoice_id, isouter=True
                ).join(
                    ObjectStatus, ObjectStatus.object_status_id == Invoice.object_status_id, isouter=True
                ).join(
                    CatStatus, CatStatus.cat_status_id == ObjectStatus.cat_status_id, isouter=True
                ).order_by(Customers.long_name.asc())
            ).where(
                Invoice.cat_metodopago_sat_id == PUE_cat_metodopago_sat_id
            ).where(
                Invoice.object_status_id.in_(status)
            )

            if company is not None:
                query = query.where(Invoice.company_id == company)

            if customer is not None:
                query = query.where(Invoice.customer_id == customer)

            if start_date is not None and end_date is not None:
                query = query.where(Invoice.date_invoice.between(start_date, end_date))
            
            if start_date is not None and end_date is None:
                query = query.where(Invoice.date_invoice >= start_date)

            allPUEInvoices = self.session_manager.session.exec(query).all()
            return allPUEInvoices
        except Exception as e:
            self.logger.error(f"\nError at get_pue_invoices: {str(e)}\n")
            return {"error": str(e)}

    def update_invoices_ppd(self, invoice_ids):
        try:
            PPD_cat_metodopago_sat_id = self.session_manager.session.query(CatMetodoPagoSat.cat_metodopago_sat_id).where(CatMetodoPagoSat.short_name == "PPD").first()
            if PPD_cat_metodopago_sat_id is None:
                raise Exception("PPD cat_metodopago_sat_id not found")
            PPD_cat_metodopago_sat_id = PPD_cat_metodopago_sat_id[0]

            for invoice_id in invoice_ids:
                foundInvoice = self.session_manager.session.query(Invoice).filter(Invoice.invoice_id == invoice_id).one_or_none()
                if foundInvoice is None:
                    return {"error": f"Invoice with id {invoice_id} not found"}
                foundInvoice.cat_metodopago_sat_id = PPD_cat_metodopago_sat_id
                self.session_manager.session.add(foundInvoice)
            return random.randint(1, 1000)
        except Exception as e:
            self.logger.error(f"\nError at update_invoices_ppd: {str(e)}\n")
            return {"error": str(e)}

    # VERSION ESTABLE
    # def internal_cancelation_payment_complement(self, id):
    #     try:
    #         CANCELADO_object_status_id = PaymentSupplementStatus.CANCELADO.value
    #         CREADO_object_status_id = PaymentSupplementStatus.CREADO.value

    #         foundPayment = self.session_manager.session.query(
    #             PaymentSupplement,
    #             PaymentSupplementFixedData, # a 1
    #             PaymentSupplementDoctoRel, # a N
    #             PaymentSupplementTaxes, # a N
    #             PaymentSupplementTotalTaxes, # a 1
    #             PaymentSupplementComplement, # a N

    #             PaymentSupplementDataBanking, # a 1
    #             PaymentSupplementGroup, # a N se omite de la cancelacion
    #         ).join(
    #             PaymentSupplementFixedData, PaymentSupplementFixedData.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter = True
    #         ).join(
    #             PaymentSupplementDoctoRel, PaymentSupplementDoctoRel.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter = True
    #         ).join(
    #             PaymentSupplementDataBanking, PaymentSupplementDataBanking.payment_supplement_data_banking_id == PaymentSupplement.payment_supplement_data_banking_id, isouter = True
    #         ).join(
    #             PaymentSupplementGroup, PaymentSupplementGroup.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter = True
    #         ).join(
    #             PaymentSupplementTaxes, PaymentSupplementTaxes.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter = True
    #         ).join(
    #             PaymentSupplementTotalTaxes, PaymentSupplementTotalTaxes.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter = True
    #         ).join(
    #             PaymentSupplementComplement, PaymentSupplementComplement.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter = True
    #         ).filter(PaymentSupplement.payment_supplement_id == id).one_or_none()

    #         if foundPayment is None:
    #             return {"error": f"Payment Supplement with id {id} not found"}

    #         [
    #             foundPaymentSupplement, 
    #             foundPaymentSupplementFixedData, 
    #             foundPaymentSupplementDoctoRel, 
    #             foundPaymentSupplementTaxes, 
    #             foundPaymentSupplementTotalTaxes,
    #             foundPaymentSupplementComplement, 
    #             foundPaymentSupplementDataBanking,
    #             foundPaymentSupplementGroup, 
    #         ] = foundPayment

    #         if foundPaymentSupplement is None:
    #             return {"error": f"Payment Supplement with id {id} not found"}
    #         if foundPaymentSupplementFixedData is None:
    #             return {"error": f"Payment Supplement Fixed Data not found"}
    #         if foundPaymentSupplementDoctoRel is None:
    #             return {"error": f"Payment Supplement DoctoRel not found"}
    #         if foundPaymentSupplementTaxes is None:
    #             return {"error": f"Payment Supplement Taxes not found"}
    #         if foundPaymentSupplementTotalTaxes is None:
    #             return {"error": f"Payment Supplement Total Taxes not found"}
    #         if foundPaymentSupplementComplement is None:
    #             return {"error": f"Payment Supplement Complement not found"}

    #         foundPaymentSupplement.object_status_id = CANCELADO_object_status_id

    #         duplicatedPaymentSupplementComplementNewId = uuid7()
    #         duplicatedPaymentSupplementTaxNewId = uuid7()

    #         duplicatedPaymentSupplement = PaymentSupplement(
    #             payment_supplement_id=uuid7(),
    #             payment_supplement_data_banking_id=foundPaymentSupplement.payment_supplement_data_banking_id or None,
    #             folio=foundPaymentSupplement.folio or None,
    #             subsidiary_id=foundPaymentSupplement.subsidiary_id or None,
    #             payment_id=foundPaymentSupplement.payment_id or None,
    #             object_status_id=CREADO_object_status_id,
    #             payment_supplement_year=foundPaymentSupplement.payment_supplement_year or None,
    #             payment_operation_number=foundPaymentSupplement.payment_operation_number or None,
    #             payment_amount=foundPaymentSupplement.payment_amount or None,
    #             payment_exchange_rate=foundPaymentSupplement.payment_exchange_rate or None,
    #             payment_currency=foundPaymentSupplement.payment_currency or None,
    #             cat_moneda_sat_id=foundPaymentSupplement.cat_moneda_sat_id or None,
    #             payment_forma_pago=foundPaymentSupplement.payment_forma_pago or None,
    #             cat_formapago_sat_id=foundPaymentSupplement.cat_formapago_sat_id or None,
    #             created_by=foundPaymentSupplement.created_by or None,
    #         )

    #         duplicatedPaymentSupplementFixedData = PaymentSupplementFixedData(
    #             payment_supplement_fixed_data_id=uuid7(),
    #             payment_supplement_id=duplicatedPaymentSupplement.payment_supplement_id,
    #             formatted_folio=foundPaymentSupplementFixedData.formatted_folio or None,
    #             company_id=foundPaymentSupplementFixedData.company_id or None,
    #             company_zip_code=foundPaymentSupplementFixedData.company_zip_code or None,
    #             regimen_fiscal_emisor=foundPaymentSupplementFixedData.regimen_fiscal_emisor or None,
    #             rfc_emisor_cuenta_ordenante=foundPaymentSupplementFixedData.rfc_emisor_cuenta_ordenante or None,
    #             pago_fecha_pago=foundPaymentSupplementFixedData.pago_fecha_pago or None,
    #             rfc_receptor=foundPaymentSupplementFixedData.rfc_receptor or None,
    #             customer_id=foundPaymentSupplementFixedData.customer_id or None,
    #             customer_name_id=foundPaymentSupplementFixedData.customer_name_id or None,
    #             customer_address_id=foundPaymentSupplementFixedData.customer_address_id or None,
    #             ri=foundPaymentSupplementFixedData.ri or None,
    #             id_direccion_emision=foundPaymentSupplementFixedData.id_direccion_emision or None,
    #             id_externo_receptor=foundPaymentSupplementFixedData.id_externo_receptor or None,
    #             receptor_short_name=foundPaymentSupplementFixedData.receptor_short_name or None,
    #             receptor_name=foundPaymentSupplementFixedData.receptor_name or None,
    #             regimen_fiscal_receptor=foundPaymentSupplementFixedData.regimen_fiscal_receptor or None,
    #             domicilio_fiscal_receptor=foundPaymentSupplementFixedData.domicilio_fiscal_receptor or None,
    #             created_by=foundPaymentSupplementFixedData.created_by or None,
    #         )

    #         duplicatedPaymentSupplementDoctoRel = PaymentSupplementDoctoRel(
    #             payment_supplement_docto_rel_id=uuid7(),
    #             payment_supplement_id=duplicatedPaymentSupplement.payment_supplement_id,
    #             payment_supplement_complement_id=duplicatedPaymentSupplementComplementNewId,
    #             payment_supplement_tax_id=duplicatedPaymentSupplementTaxNewId,
    #             invoice_id=foundPaymentSupplementDoctoRel.invoice_id or None,
    #             folio=foundPaymentSupplementDoctoRel.folio or None,
    #             serie=foundPaymentSupplementDoctoRel.serie or None,
    #             objeto_impuesto=foundPaymentSupplementDoctoRel.objeto_impuesto or None,
    #             equivalencia=foundPaymentSupplementDoctoRel.equivalencia or None,
    #             importe_saldo_insoluto=foundPaymentSupplementDoctoRel.importe_saldo_insoluto or None,
    #             importe_pagado=foundPaymentSupplementDoctoRel.importe_pagado or None,
    #             importe_saldo_anterior=foundPaymentSupplementDoctoRel.importe_saldo_anterior or None,
    #             parcialidad=foundPaymentSupplementDoctoRel.parcialidad or None,
    #             metodo_pago=foundPaymentSupplementDoctoRel.metodo_pago or None,
    #             cat_metodopago_sat_id=foundPaymentSupplementDoctoRel.cat_metodopago_sat_id or None,
    #             moneda=foundPaymentSupplementDoctoRel.moneda or None,
    #             cat_moneda_sat_id=foundPaymentSupplementDoctoRel.cat_moneda_sat_id or None,
    #             uuid_docto_rel=foundPaymentSupplementDoctoRel.uuid_docto_rel or None,
    #             created_by=foundPaymentSupplementDoctoRel.created_by or None,
    #         )

    #         duplicatedPaymentSupplementTaxes = PaymentSupplementTaxes(
    #             payment_supplement_tax_id=duplicatedPaymentSupplementTaxNewId,
    #             payment_supplement_id=duplicatedPaymentSupplement.payment_supplement_id,
    #             cat_taxes_id=foundPaymentSupplementTaxes.cat_taxes_id or None,
    #             base=foundPaymentSupplementTaxes.base or None,
    #             importe=foundPaymentSupplementTaxes.importe or None,
    #             codigo_multiple=foundPaymentSupplementTaxes.codigo_multiple or None,
    #             created_by=foundPaymentSupplementTaxes.created_by or None,
    #         )

    #         duplicatedPaymentSupplementTotalTaxes = PaymentSupplementTotalTaxes(
    #             payment_supplement_total_taxes_id=uuid7(),
    #             payment_supplement_id=duplicatedPaymentSupplement.payment_supplement_id,
    #             total_base_iva_exento=foundPaymentSupplementTotalTaxes.total_base_iva_exento or None,
    #             total_impuesto_iva_cero=foundPaymentSupplementTotalTaxes.total_impuesto_iva_cero or None,
    #             total_base_iva_cero=foundPaymentSupplementTotalTaxes.total_base_iva_cero or None,
    #             total_impuesto_iva_8=foundPaymentSupplementTotalTaxes.total_impuesto_iva_8 or None,
    #             total_base_iva_8=foundPaymentSupplementTotalTaxes.total_base_iva_8 or None,
    #             total_impuesto_iva_16=foundPaymentSupplementTotalTaxes.total_impuesto_iva_16 or None,
    #             total_base_iva_16=foundPaymentSupplementTotalTaxes.total_base_iva_16 or None,
    #             total_retenciones_ieps=foundPaymentSupplementTotalTaxes.total_retenciones_ieps or None,
    #             total_retenciones_isr=foundPaymentSupplementTotalTaxes.total_retenciones_isr or None,
    #             total_retenciones_iva=foundPaymentSupplementTotalTaxes.total_retenciones_iva or None,
    #             created_by=foundPaymentSupplementTotalTaxes.created_by or None,
    #         )

    #         duplicatedPaymentSupplementComplement = PaymentSupplementComplement(
    #             payment_supplement_complement_id=duplicatedPaymentSupplementComplementNewId,
    #             payment_supplement_id=duplicatedPaymentSupplement.payment_supplement_id,
    #             payment_supplement_data_banking_id=foundPaymentSupplementComplement.payment_supplement_data_banking_id or None,
    #             payment_supplement_tax_id=foundPaymentSupplementComplement.payment_supplement_tax_id or None,
    #             payment_id=foundPaymentSupplementComplement.payment_id or None,
    #             payment_forma_pago=foundPaymentSupplementComplement.payment_forma_pago or None,
    #             cat_formapago_sat_id=foundPaymentSupplementComplement.cat_formapago_sat_id or None,
    #             pago_fecha_pago=foundPaymentSupplementComplement.pago_fecha_pago or None,
    #             payment_currency=foundPaymentSupplementComplement.payment_currency or None,
    #             payment_exchange_rate=foundPaymentSupplementComplement.payment_exchange_rate or None,
    #             payment_pago_monto=foundPaymentSupplementComplement.payment_pago_monto or None,
    #             payment_operation_number=foundPaymentSupplementComplement.payment_operation_number or None,
    #             payment_objeto_imp_dr=foundPaymentSupplementComplement.payment_objeto_imp_dr or None,
    #             pay_id=foundPaymentSupplementComplement.pay_id or None,
    #             created_by=foundPaymentSupplementComplement.created_by or None,
    #         )

    #         duplicatedPaymentSupplementDataBanking = None
    #         duplicatedPaymentSupplementGroup = None

    #         if foundPaymentSupplementDataBanking is not None:
    #             duplicatedPaymentSupplementDataBanking = PaymentSupplementDataBanking(
    #                 payment_supplement_data_banking_id=uuid7(),
    #                 cat_banking_institution_id=foundPaymentSupplementDataBanking.cat_banking_institution_id or None,
    #                 pago_rfc_emisor_cta_ord=foundPaymentSupplementDataBanking.pago_rfc_emisor_cta_ord or None,
    #                 pago_nom_banco_ord_ext=foundPaymentSupplementDataBanking.pago_nom_banco_ord_ext or None,
    #                 pago_cta_ordenante=foundPaymentSupplementDataBanking.pago_cta_ordenante or None,
    #                 pago_rfc_emisor_cta_ben=foundPaymentSupplementDataBanking.pago_rfc_emisor_cta_ben or None,
    #                 pago_cta_beneficiario=foundPaymentSupplementDataBanking.pago_cta_beneficiario or None,
    #                 pago_tipo_cad_pago=foundPaymentSupplementDataBanking.pago_tipo_cad_pago or None,
    #                 pago_cert_pago=foundPaymentSupplementDataBanking.pago_cert_pago or None,
    #                 pago_cad_pago=foundPaymentSupplementDataBanking.pago_cad_pago or None,
    #                 pago_sello_pago=foundPaymentSupplementDataBanking.pago_sello_pago or None,
    #                 created_by=foundPaymentSupplementDataBanking.created_by or None,
    #             )

    #         if foundPaymentSupplementGroup is not None:
    #             duplicatedPaymentSupplementGroup = PaymentSupplementGroup(
    #                 payment_supplement_group_id=uuid7(),
    #                 payment_supplement_id=duplicatedPaymentSupplement.payment_supplement_id,
    #                 group_number=foundPaymentSupplementGroup.group_number or None,
    #                 payment_id=foundPaymentSupplementGroup.payment_id or None,
    #                 created_by=foundPaymentSupplementGroup.created_by or None,
    #             )

    #         self.session_manager.session.add(duplicatedPaymentSupplement)
    #         self.session_manager.session.add(duplicatedPaymentSupplementFixedData)
    #         self.session_manager.session.add(duplicatedPaymentSupplementTaxes)
    #         self.session_manager.session.add(duplicatedPaymentSupplementTotalTaxes)
    #         self.session_manager.session.commit()
    #         self.session_manager.session.add(duplicatedPaymentSupplementComplement)
    #         self.session_manager.session.add(duplicatedPaymentSupplementDoctoRel)

    #         if duplicatedPaymentSupplementDataBanking is not None:
    #             self.session_manager.session.add(duplicatedPaymentSupplementDataBanking)

    #         if duplicatedPaymentSupplementGroup is not None:
    #             self.session_manager.session.add(duplicatedPaymentSupplementGroup)

    #         self.session_manager.session.add(foundPaymentSupplement)
    #         self.session_manager.session.commit()

    #         return random.randint(1, 1000)
    #     except Exception as e:
    #         self.logger.error(f"\nError at internal_cancelation_payment_complement: {str(e)}\n")
    #         return {"error": str(e)}  

    def internal_cancelation_payment_complement(self, id):
        try:
            CANCELADO_object_status_id = PaymentSupplementStatus.CANCELADO.value
            CREADO_object_status_id = PaymentSupplementStatus.CREADO.value

            foundPayment = self.session_manager.session.query(
                PaymentSupplement,
                PaymentSupplementFixedData, # a 1
                PaymentSupplementTotalTaxes, # a 1

                #PUEDEN NO VENIR
                PaymentSupplementDataBanking, # a 1

                #HACER CONSULTAS APARTE, PUEDEN SER VARIOS
                # PaymentSupplementDoctoRel, # a N
                # PaymentSupplementTaxes, # a N
                # PaymentSupplementComplement, # a N
            ).join(
                PaymentSupplementFixedData, PaymentSupplementFixedData.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter = True
            ).join(
                PaymentSupplementDataBanking, PaymentSupplementDataBanking.payment_supplement_data_banking_id == PaymentSupplement.payment_supplement_data_banking_id, isouter = True
            ).join(
                PaymentSupplementTotalTaxes, PaymentSupplementTotalTaxes.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter = True
            ).filter(PaymentSupplement.payment_supplement_id == id).one_or_none()

            if foundPayment is None:
                return {"error": f"Payment Supplement with id {id} not found"}

            [
                foundPaymentSupplement, 
                foundPaymentSupplementFixedData,
                foundPaymentSupplementTotalTaxes,
                foundPaymentSupplementDataBanking,
            ] = foundPayment

            if foundPaymentSupplement is None:
                return {"error": f"Payment Supplement with id {id} not found"}
            if foundPaymentSupplementFixedData is None:
                return {"error": f"Payment Supplement Fixed Data not found"}
            if foundPaymentSupplementTotalTaxes is None:
                return {"error": f"Payment Supplement Total Taxes not found"}

            foundPaymentSupplement.object_status_id = CANCELADO_object_status_id
            foundPaymentSupplement.updated_at = pendulum.now(TZ)

            duplicatedPaymentSupplement = PaymentSupplement(
                payment_supplement_id=uuid7(),
                payment_supplement_data_banking_id=foundPaymentSupplement.payment_supplement_data_banking_id or None,
                folio=foundPaymentSupplement.folio or None,
                subsidiary_id=foundPaymentSupplement.subsidiary_id or None,
                payment_id=foundPaymentSupplement.payment_id or None,
                object_status_id=CREADO_object_status_id,
                payment_supplement_year=foundPaymentSupplement.payment_supplement_year or None,
                payment_operation_number=foundPaymentSupplement.payment_operation_number or None,
                payment_amount=foundPaymentSupplement.payment_amount or None,
                payment_exchange_rate=foundPaymentSupplement.payment_exchange_rate or None,
                payment_currency=foundPaymentSupplement.payment_currency or None,
                cat_moneda_sat_id=foundPaymentSupplement.cat_moneda_sat_id or None,
                payment_forma_pago=foundPaymentSupplement.payment_forma_pago or None,
                cat_formapago_sat_id=foundPaymentSupplement.cat_formapago_sat_id or None,
                created_by=foundPaymentSupplement.created_by or None,
                created_at=pendulum.now(TZ)
            )

            duplicatedPaymentSupplementFixedData = PaymentSupplementFixedData(
                payment_supplement_fixed_data_id=uuid7(),
                payment_supplement_id=duplicatedPaymentSupplement.payment_supplement_id,
                formatted_folio=foundPaymentSupplementFixedData.formatted_folio or None,
                company_id=foundPaymentSupplementFixedData.company_id or None,
                company_zip_code=foundPaymentSupplementFixedData.company_zip_code or None,
                regimen_fiscal_emisor=foundPaymentSupplementFixedData.regimen_fiscal_emisor or None,
                rfc_emisor_cuenta_ordenante=foundPaymentSupplementFixedData.rfc_emisor_cuenta_ordenante or None,
                pago_fecha_pago=foundPaymentSupplementFixedData.pago_fecha_pago or None,
                rfc_receptor=foundPaymentSupplementFixedData.rfc_receptor or None,
                customer_id=foundPaymentSupplementFixedData.customer_id or None,
                customer_name_id=foundPaymentSupplementFixedData.customer_name_id or None,
                customer_address_id=foundPaymentSupplementFixedData.customer_address_id or None,
                ri=foundPaymentSupplementFixedData.ri or None,
                id_direccion_emision=foundPaymentSupplementFixedData.id_direccion_emision or None,
                id_externo_receptor=foundPaymentSupplementFixedData.id_externo_receptor or None,
                receptor_short_name=foundPaymentSupplementFixedData.receptor_short_name or None,
                receptor_name=foundPaymentSupplementFixedData.receptor_name or None,
                regimen_fiscal_receptor=foundPaymentSupplementFixedData.regimen_fiscal_receptor or None,
                domicilio_fiscal_receptor=foundPaymentSupplementFixedData.domicilio_fiscal_receptor or None,
                created_by=foundPaymentSupplementFixedData.created_by or None,
                created_at=pendulum.now(TZ)
            )

            duplicatedPaymentSupplementTotalTaxes = PaymentSupplementTotalTaxes(
                payment_supplement_total_taxes_id=uuid7(),
                payment_supplement_id=duplicatedPaymentSupplement.payment_supplement_id,
                total_base_iva_exento=foundPaymentSupplementTotalTaxes.total_base_iva_exento or None,
                total_impuesto_iva_cero=foundPaymentSupplementTotalTaxes.total_impuesto_iva_cero or None,
                total_base_iva_cero=foundPaymentSupplementTotalTaxes.total_base_iva_cero or None,
                total_impuesto_iva_8=foundPaymentSupplementTotalTaxes.total_impuesto_iva_8 or None,
                total_base_iva_8=foundPaymentSupplementTotalTaxes.total_base_iva_8 or None,
                total_impuesto_iva_16=foundPaymentSupplementTotalTaxes.total_impuesto_iva_16 or None,
                total_base_iva_16=foundPaymentSupplementTotalTaxes.total_base_iva_16 or None,
                total_retenciones_ieps=foundPaymentSupplementTotalTaxes.total_retenciones_ieps or None,
                total_retenciones_isr=foundPaymentSupplementTotalTaxes.total_retenciones_isr or None,
                total_retenciones_iva=foundPaymentSupplementTotalTaxes.total_retenciones_iva or None,
                created_by=foundPaymentSupplementTotalTaxes.created_by or None,
                created_at=pendulum.now(TZ)
            )

            duplicatedPaymentSupplementDataBanking = None

            if foundPaymentSupplementDataBanking is not None:
                duplicatedPaymentSupplementDataBanking = PaymentSupplementDataBanking(
                    payment_supplement_data_banking_id=uuid7(),
                    cat_banking_institution_id=foundPaymentSupplementDataBanking.cat_banking_institution_id or None,
                    pago_rfc_emisor_cta_ord=foundPaymentSupplementDataBanking.pago_rfc_emisor_cta_ord or None,
                    pago_nom_banco_ord_ext=foundPaymentSupplementDataBanking.pago_nom_banco_ord_ext or None,
                    pago_cta_ordenante=foundPaymentSupplementDataBanking.pago_cta_ordenante or None,
                    pago_rfc_emisor_cta_ben=foundPaymentSupplementDataBanking.pago_rfc_emisor_cta_ben or None,
                    pago_cta_beneficiario=foundPaymentSupplementDataBanking.pago_cta_beneficiario or None,
                    pago_tipo_cad_pago=foundPaymentSupplementDataBanking.pago_tipo_cad_pago or None,
                    pago_cert_pago=foundPaymentSupplementDataBanking.pago_cert_pago or None,
                    pago_cad_pago=foundPaymentSupplementDataBanking.pago_cad_pago or None,
                    pago_sello_pago=foundPaymentSupplementDataBanking.pago_sello_pago or None,
                    created_by=foundPaymentSupplementDataBanking.created_by or None,
                    created_at=pendulum.now(TZ)
                )

            self.session_manager.session.add(duplicatedPaymentSupplement)
            self.session_manager.session.add(duplicatedPaymentSupplementFixedData)
            self.session_manager.session.add(duplicatedPaymentSupplementTotalTaxes)
            self.session_manager.session.commit()

            if duplicatedPaymentSupplementDataBanking is not None:
                self.session_manager.session.add(duplicatedPaymentSupplementDataBanking)

            self.session_manager.session.add(foundPaymentSupplement)

            allAsociatedComplements = self.session_manager.session.query(
                PaymentSupplementComplement.payment_supplement_complement_id,
                PaymentSupplementComplement.payment_supplement_id,
                PaymentSupplementComplement.payment_supplement_data_banking_id,
                PaymentSupplementComplement.payment_supplement_tax_id,
                PaymentSupplementComplement.payment_id,
                PaymentSupplementComplement.payment_forma_pago,
                PaymentSupplementComplement.cat_formapago_sat_id,
                PaymentSupplementComplement.pago_fecha_pago,
                PaymentSupplementComplement.payment_currency,
                PaymentSupplementComplement.payment_exchange_rate,
                PaymentSupplementComplement.payment_pago_monto,
                PaymentSupplementComplement.payment_operation_number,
                PaymentSupplementComplement.payment_objeto_imp_dr,
                PaymentSupplementComplement.pay_id,
                PaymentSupplementComplement.created_by
            ).filter(
                PaymentSupplementComplement.payment_supplement_id == foundPaymentSupplement.payment_supplement_id
            ).all()

            if not allAsociatedComplements:
                return {"error": f"Payment Supplement Complements not found"}

            for paymentSupplementComplement in allAsociatedComplements:

                foundComplementTaxes = self.session_manager.session.query(
                    PaymentSupplementTaxes.payment_supplement_tax_id,
                    PaymentSupplementTaxes.payment_supplement_id,
                    PaymentSupplementTaxes.cat_taxes_id,
                    PaymentSupplementTaxes.base,
                    PaymentSupplementTaxes.importe,
                    PaymentSupplementTaxes.codigo_multiple,
                    PaymentSupplementTaxes.created_by
                ).filter(
                    paymentSupplementComplement.payment_supplement_tax_id == PaymentSupplementTaxes.payment_supplement_tax_id
                ).one_or_none()

                if foundComplementTaxes is None:
                    return {"error": f"Payment Supplement Taxes not found in Payment Supplement Complement with id {paymentSupplementComplement.payment_supplement_complement_id}"}
                
                duplicatedComplementTaxes = PaymentSupplementTaxes(
                    payment_supplement_tax_id=uuid7(),
                    payment_supplement_id=duplicatedPaymentSupplement.payment_supplement_id,
                    cat_taxes_id=foundComplementTaxes.cat_taxes_id or None,
                    base=foundComplementTaxes.base or None,
                    importe=foundComplementTaxes.importe or None,
                    codigo_multiple=foundComplementTaxes.codigo_multiple or None,
                    created_by=foundComplementTaxes.created_by or None,
                    created_at=pendulum.now(TZ)
                )

                duplicatedPaymentSupplementComplement = PaymentSupplementComplement(
                    payment_supplement_complement_id=uuid7(),
                    payment_supplement_id=duplicatedPaymentSupplement.payment_supplement_id,
                    payment_supplement_data_banking_id=getattr(duplicatedPaymentSupplementDataBanking, 'payment_supplement_data_banking_id', None),
                    payment_supplement_tax_id=duplicatedComplementTaxes.payment_supplement_tax_id or None,
                    payment_id=paymentSupplementComplement.payment_id or None,
                    payment_forma_pago=paymentSupplementComplement.payment_forma_pago or None,
                    cat_formapago_sat_id=paymentSupplementComplement.cat_formapago_sat_id or None,
                    pago_fecha_pago=paymentSupplementComplement.pago_fecha_pago or None,
                    payment_currency=paymentSupplementComplement.payment_currency or None,
                    payment_exchange_rate=paymentSupplementComplement.payment_exchange_rate or None,
                    payment_pago_monto=paymentSupplementComplement.payment_pago_monto or None,
                    payment_operation_number=paymentSupplementComplement.payment_operation_number or None,
                    payment_objeto_imp_dr=paymentSupplementComplement.payment_objeto_imp_dr or None,
                    pay_id=paymentSupplementComplement.pay_id or None,
                    created_by=paymentSupplementComplement.created_by or None,
                    created_at=pendulum.now(TZ)
                )

                self.session_manager.session.add(duplicatedComplementTaxes)
                self.session_manager.session.commit()
                self.session_manager.session.add(duplicatedPaymentSupplementComplement)

                allAsociatedDoctoRel = self.session_manager.session.query(
                    PaymentSupplementDoctoRel.payment_supplement_docto_rel_id,
                    PaymentSupplementDoctoRel.payment_supplement_id,
                    PaymentSupplementDoctoRel.payment_supplement_complement_id,
                    PaymentSupplementDoctoRel.payment_supplement_tax_id,
                    PaymentSupplementDoctoRel.invoice_id,
                    PaymentSupplementDoctoRel.folio,
                    PaymentSupplementDoctoRel.serie,
                    PaymentSupplementDoctoRel.objeto_impuesto,
                    PaymentSupplementDoctoRel.equivalencia,
                    PaymentSupplementDoctoRel.importe_saldo_insoluto,
                    PaymentSupplementDoctoRel.importe_pagado,
                    PaymentSupplementDoctoRel.importe_saldo_anterior,
                    PaymentSupplementDoctoRel.parcialidad,
                    PaymentSupplementDoctoRel.metodo_pago,
                    PaymentSupplementDoctoRel.cat_metodopago_sat_id,
                    PaymentSupplementDoctoRel.moneda,
                    PaymentSupplementDoctoRel.cat_moneda_sat_id,
                    PaymentSupplementDoctoRel.uuid_docto_rel,
                    PaymentSupplementDoctoRel.created_by
                ).filter(
                    PaymentSupplementDoctoRel.payment_supplement_complement_id == paymentSupplementComplement.payment_supplement_complement_id
                ).all()

                if not allAsociatedDoctoRel:
                    return {"error": f"Payment Supplement DoctoRel not found in Payment Supplement Complement with id {paymentSupplementComplement.payment_supplement_complement_id}"}

                for paymentSupplementDoctoRel in allAsociatedDoctoRel:
                    foundDoctoRelTaxes = self.session_manager.session.query(
                        PaymentSupplementTaxes.payment_supplement_tax_id,
                        PaymentSupplementTaxes.payment_supplement_id,
                        PaymentSupplementTaxes.cat_taxes_id,
                        PaymentSupplementTaxes.base,
                        PaymentSupplementTaxes.importe,
                        PaymentSupplementTaxes.codigo_multiple,
                        PaymentSupplementTaxes.created_by
                    ).filter(
                        paymentSupplementDoctoRel.payment_supplement_tax_id == PaymentSupplementTaxes.payment_supplement_tax_id
                    ).one_or_none()

                    if foundDoctoRelTaxes is None:
                        return {"error": f"Payment Supplement Taxes not found in Payment Supplement DoctoRel with id {paymentSupplementDoctoRel.payment_supplement_docto_rel_id}"}

                    duplicatedDoctoRelTaxes = PaymentSupplementTaxes(
                        payment_supplement_tax_id=uuid7(),
                        payment_supplement_id=duplicatedPaymentSupplement.payment_supplement_id,
                        cat_taxes_id=foundDoctoRelTaxes.cat_taxes_id or None,
                        base=foundDoctoRelTaxes.base or None,
                        importe=foundDoctoRelTaxes.importe or None,
                        codigo_multiple=foundDoctoRelTaxes.codigo_multiple or None,
                        created_by=foundDoctoRelTaxes.created_by or None,
                        created_at=pendulum.now(TZ)
                    )

                    duplicatedPaymentSupplementDoctoRel = PaymentSupplementDoctoRel(
                        payment_supplement_docto_rel_id=uuid7(),
                        payment_supplement_id=duplicatedPaymentSupplement.payment_supplement_id,
                        payment_supplement_complement_id=duplicatedPaymentSupplementComplement.payment_supplement_complement_id,
                        payment_supplement_tax_id=duplicatedDoctoRelTaxes.payment_supplement_tax_id or None,
                        invoice_id=paymentSupplementDoctoRel.invoice_id or None,
                        folio=paymentSupplementDoctoRel.folio or None,
                        serie=paymentSupplementDoctoRel.serie or None,
                        objeto_impuesto=paymentSupplementDoctoRel.objeto_impuesto or None,
                        equivalencia=paymentSupplementDoctoRel.equivalencia or None,
                        importe_saldo_insoluto=paymentSupplementDoctoRel.importe_saldo_insoluto or None,
                        importe_pagado=paymentSupplementDoctoRel.importe_pagado or None,
                        importe_saldo_anterior=paymentSupplementDoctoRel.importe_saldo_anterior or None,
                        parcialidad=paymentSupplementDoctoRel.parcialidad or None,
                        metodo_pago=paymentSupplementDoctoRel.metodo_pago or None,
                        cat_metodopago_sat_id=paymentSupplementDoctoRel.cat_metodopago_sat_id or None,
                        moneda=paymentSupplementDoctoRel.moneda or None,
                        cat_moneda_sat_id=paymentSupplementDoctoRel.cat_moneda_sat_id or None,
                        uuid_docto_rel=paymentSupplementDoctoRel.uuid_docto_rel or None,
                        created_by=paymentSupplementDoctoRel.created_by or None,
                        created_at=pendulum.now(TZ)
                    )

                    self.session_manager.session.add(duplicatedDoctoRelTaxes)
                    self.session_manager.session.commit()
                    self.session_manager.session.add(duplicatedPaymentSupplementDoctoRel)

            return random.randint(1, 1000)
        except Exception as e:
            self.logger.error(f"\nError at internal_cancelation_payment_complement: {str(e)}\n")
            return {"error": str(e)} 

    def get_related_invoices_payment_complement(self, id):
        try:
            # query = (
            #     select(
            #         Invoice.invoice_id.label("id"),
            #         Invoice.date_invoice,
            #         Invoice.iva_amount,
            #         Invoice.subtotal,
            #         Invoice.total,
            #         InvoiceFixData.formatted_folio.label("invoice_folio"),
            #         PaymentSupplementDoctoRel.parcialidad,
            #         PaymentSupplementDoctoRel.importe_saldo_insoluto,
            #         PaymentSupplementDoctoRel.importe_saldo_anterior,
            #         CatStatus.name.label("status"),
            #         Subsidiaries.name.label("subsidiary_name"),
            #     ).join(
            #         PaymentSupplementDoctoRel, PaymentSupplementDoctoRel.invoice_id == Invoice.invoice_id, isouter=True
            #     ).join(
            #         InvoiceFixData, InvoiceFixData.invoice_id == Invoice.invoice_id, isouter=True
            #     ).join(
            #         ObjectStatus, ObjectStatus.object_status_id == Invoice.object_status_id, isouter=True
            #     ).join(
            #         CatStatus, CatStatus.cat_status_id == ObjectStatus.cat_status_id, isouter=True
            #     ).join(
            #         Subsidiaries, Subsidiaries.subsidiary_id == Invoice.subsidiary_id, isouter=True
            #     ).where(
            #         PaymentSupplementDoctoRel.payment_supplement_id == id
            #     ).distinct(
            #         Invoice.invoice_id
            #     )
            # )

            # foundInvoices = self.session_manager.session.exec(query).all()

            # if len(foundInvoices) == 0:
            #     return {"error": f"No se encontraron facturas relacionadas con el complemento de pago con id {id}"}
            # return foundInvoices

            result = []

            allAsociatedComplements = self.session_manager.session.query(
                PaymentSupplementComplement.payment_supplement_complement_id.label("id"),
                PaymentSupplementComplement.payment_supplement_complement_id,
                PaymentSupplementComplement.payment_id,
                Payment.bank_deposit_id,
                BankDeposit.reference_bankfeed,
                BankDeposit.customer_id,
                BankDeposit.bank_deposit_date,
                BankDeposit.exchange_type,
                BankDeposit.cat_moneda_sat_id,
                Customers.name.label("customer_name"),
                CatMonedaSat.name.label("currency_name"),
            ).join(
                Payment, Payment.payment_id == PaymentSupplementComplement.payment_id, isouter=True
            ).join(
                BankDeposit, BankDeposit.bank_deposit_id == Payment.bank_deposit_id, isouter=True
            ).join(
                Customers, Customers.customer_id == BankDeposit.customer_id, isouter=True
            ).join(
                CatMonedaSat, CatMonedaSat.cat_moneda_sat_id == BankDeposit.cat_moneda_sat_id, isouter=True
            ).filter(
                PaymentSupplementComplement.payment_supplement_id == id
            ).all()
            if not allAsociatedComplements:
                return {"error": f"Payment Supplement Complements not found"}

            for paymentSupplementComplement in allAsociatedComplements:
                complementDictionary = paymentSupplementComplement._asdict()

                foundDoctoRel = self.session_manager.session.query(
                    PaymentSupplementDoctoRel.payment_supplement_docto_rel_id.label("id"),
                    PaymentSupplementDoctoRel.invoice_id,
                    PaymentSupplementDoctoRel.parcialidad,
                    PaymentSupplementDoctoRel.importe_saldo_insoluto,
                    PaymentSupplementDoctoRel.importe_saldo_anterior,
                    Invoice.subtotal,
                    Invoice.total,
                    Invoice.date_invoice,
                    Invoice.iva_amount,
                    InvoiceFixData.formatted_folio.label("invoice_folio"),
                    CatStatus.name.label("status"),
                    Subsidiaries.name.label("subsidiary_name"),
                ).join(
                    Invoice, Invoice.invoice_id == PaymentSupplementDoctoRel.invoice_id, isouter=True
                ).join(
                    ObjectStatus, ObjectStatus.object_status_id == Invoice.object_status_id, isouter=True
                ).join(
                    CatStatus, CatStatus.cat_status_id == ObjectStatus.cat_status_id, isouter=True
                ).join(
                    Subsidiaries, Subsidiaries.subsidiary_id == Invoice.subsidiary_id, isouter=True
                ).join(
                    InvoiceFixData, InvoiceFixData.invoice_id == PaymentSupplementDoctoRel.invoice_id, isouter=True
                ).filter(
                    PaymentSupplementDoctoRel.payment_supplement_complement_id == paymentSupplementComplement.payment_supplement_complement_id
                ).all()

                complementDictionary["invoices"] = []

                if not foundDoctoRel:
                    return {"error": f"Payment Supplement DoctoRel not found in Payment Supplement Complement with id {paymentSupplementComplement.payment_supplement_complement_id}"}

                for doctoRel in foundDoctoRel:
                    doctoRelDictionary = doctoRel._asdict()
                    complementDictionary["invoices"].append(doctoRelDictionary)

                result.append(complementDictionary)

            return result
        except Exception as e:
            self.logger.error(f"\nError at get_related_invoices_payment_complement: {str(e)}\n")
            return {"error": str(e)}