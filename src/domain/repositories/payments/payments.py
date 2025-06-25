# from fastapi import Query
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP
from math import ceil
from sqlmodel import alias, update
from sqlalchemy.orm import aliased
from typing import List
from venv import logger
from result import Ok, Err
import uuid
from sqlmodel import extract, or_, select, func, text, asc, desc, and_, update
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
from domain.entities.payments.payment_identified import IdentifiedPayments
from domain.entities.payments.payments import Payment
from domain.entities.invoice.invoices import Invoices as Invoice
from domain.entities.companies.company import Company
from domain.entities.promissory_note.invoice_promissory_note import InvoicePromissoryNote
from domain.entities.promissory_note.promissory_notes import PromissoryNote
from domain.entities.promissory_note.promissory_notes_types import PromissoryNoteType
from domain.utils.constants import Subsidiaries as SubsidiariesConstants
from domain.entities.models import PaymentInvoice
from domain.entities.payments.bank_deposit import BankDeposit
from domain.entities.catalogs.cat_banking_institutions import CatBankingInstitution
from domain.entities.payments.payment_bank_deposit import PaymentBankDeposit
from domain.entities.catalogs.cat_concept_payment import ConceptPayment
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from datetime import datetime, time, timedelta
from sqlalchemy import MetaData, Table, alias
from domain.entities.filter import FilterPaymentInvoice
from domain.utils.data_sanitization_utils import formattedStartEndDate
from domain.utils.paginate import paginate
from domain.utils.requests import RequestRPaymentInvoice
import logging
from domain.utils.constants import MAX_ROWS, TZ, WITHOUT_FOLIO, WITHOUT_CONTRACT, SOCIETY_DEFAULT
from sqlalchemy import Boolean
from domain.utils.responses import PaginationTest
from domain.utils.status_enums import Facturas, Generico, Pagos, PagosCopan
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
from domain.utils.constants import CatDocumentTypes
from domain.entities.credit.credit import CfdisRelationship
from domain.entities.catalogs.cat_series import CatSeries
from domain.entities.companies.company import CompanyNames
from domain.entities.customers.customer_names import CustomerNames
from domain.entities.customers.customer_address import CustomerAddress
from domain.entities.catalogs.cat_invoices_outer_id import CatInvoicesOuterId
from domain.utils.constants import CatTaxesIds
from application.events_manager import DOMAIN_EVENTS
from domain.entities.multi_pac.xml_set import (XmlSet)
from domain.utils.data_sanitization_utils import deep_type_to_string, sanatize_data
from domain.utils.replace_to_str import replace_to_str
from domain.entities.companies.company import CompanyNamesRegimen
from domain.entities.catalogs.cat_regimenfiscal_sat import CatRegimenfiscalSat
from domain.entities.customers.customer_names_preference import CustomerNamesPreferences
from domain.entities.customers.customer_name_regimenfiscal import CustomerNameRegimenFiscal
from domain.utils.constants import CatMetodoPagoSatIds

def precise_round(value, *args, **kwargs):
    if value is None:
        raise ValueError("Value is None at precise_round")
    decimal_value = Decimal(str(value))
    third_decimal_digit = int((decimal_value * 1000) % 10)
    if third_decimal_digit >= 5:
        return Decimal(decimal_value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)) # 45.456 -> 45.46
    else:
        return Decimal(decimal_value.quantize(Decimal('0.01'), rounding=ROUND_DOWN)) # 45.454 -> 45.454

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
    
    def update_balance_column(self, payment_id: str, balance: Decimal):
        query = select(Payment).where(Payment.payment_id == payment_id)
        payment = self.session.exec(query).one()
        payment.balance = balance
        self.session.add(payment)
        self.session.flush()
        
    def update_external_payment_record(self, payment_id: str, data: dict):
        try:
            query = update(Payment).where(Payment.payment_id == payment_id).values(**data)
            payment = self.session.exec(query).one()
            self.session.add(payment)
            self.session.flush()
        except Exception as e:
            logger.error(f"Error at update_external_payment_record: {str(e)}")
            raise e

    def sync_external_payment(self, payment_id, data):
        query = update(PaymentInvoice).where(PaymentInvoice.payment_id == payment_id).values(**data)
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
    
    def calc_invoice_balance_on_payment_disapply(self, payment_invoice_id: str) -> Decimal:
        query = select(PaymentInvoice).where(PaymentInvoice.payment_invoice_id == payment_invoice_id)
        payment_invoice = self.session.exec(query).one()
        query_invoice = select(
            Invoice.invoice_id,
            Invoice.balance
            ).where(Invoice.invoice_id == payment_invoice.invoice_id)
        invoice = self.session.exec(query_invoice).one()
        balance = round(
            invoice.balance 
            + payment_invoice.amount_total, 2)
        return Decimal(balance)
        
class IdentifiedPaymentsRepository:
    def __init__(self, session) -> None:
        self.session = session
        self.logger = logging.getLogger(__name__)
        
    def add_identified_payment(self, identified_payments_data):
        identified_payments_list = identified_payments_data.get("identified_payments") or identified_payments_data.get("idenfied_payments", [])

        for payment_data in identified_payments_list:
            cat_forma_pago_uuid = payment_data.get("cat_formapago_sat_id")
            if not cat_forma_pago_uuid and payment_data.get("cat_formapago_sat"):
                result = self.session.exec(
                    select(CatFormaPagoSat.cat_formapago_sat_id)
                    .where(CatFormaPagoSat.short_name == payment_data["cat_formapago_sat"])
                ).first()
                cat_forma_pago_uuid = result if result else None

            concept_payment_uuid = payment_data.get("cat_concept_payment_id")
            if not concept_payment_uuid and payment_data.get("cat_concept_payment"):
                result = self.session.exec(
                    select(ConceptPayment.cat_concept_payment_id)
                    .where(ConceptPayment.description == payment_data["cat_concept_payment"])
                ).first()
                concept_payment_uuid = result if result else None

            processed_data = {
                "identified_payment_id": payment_data.get("identified_payment_id", ""),
                "week": int(payment_data.get("week", 0)),
                "payment_date": payment_data.get("payment_date", ""),
                "customer_short_name": payment_data.get("customer_short_name", ""),
                "customer_name": payment_data.get("customer_name", ""),
                "exchange_rate": float(payment_data.get("exchange_rate", "0.00")), 
                "payment_amount": float(payment_data.get("payment_amount", "0").replace(",", "")),
                "payment_amount_mxn": float(payment_data.get("payment_amount_mxn", "0").replace(",", "")), 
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
        p = identified_payments_list[0]

        payment_date = datetime.strptime(p["payment_date"], "%m/%d/%Y").date()
        amount_value = float(p["payment_amount"].replace(",", ""))
        reference_value = "".join(p["reference"].strip().split()).upper()
        bank_account = p["bank_account"].strip().lstrip("0")

        sap_payments_query = select(Payment).where(
            Payment.created_by == "SAP",
            Payment.payment_date == payment_date,
            Payment.total_amount == amount_value
        )
        sap_payments = self.session.execute(sap_payments_query).scalars().all()

        if not sap_payments:
            return []

        matched = []

        for sap in sap_payments:
            if sap.customer_id:
                continue

            sap_reference = "".join((sap.description or "").strip().split()).upper()
            sap_account_clean = (sap.bank_account or "").strip().lstrip("0")

            if (
                sap_account_clean == bank_account and
                (reference_value == sap_reference or reference_value in sap_reference)
            ):
                matched.append({
                    **p,
                    "payment_id": str(sap.payment_id)
                })
                break

        return matched

    def create_relationship_payment_with_customer(self, identified_payments_list):
        if not identified_payments_list:
            return

        payment_ids = [p.get("payment_id") for p in identified_payments_list if p.get("payment_id")]
        if not payment_ids:
            return

        with self.session.no_autoflush:
            payments_query = select(Payment).where(Payment.payment_id.in_(payment_ids))
            sap_payments = self.session.execute(payments_query).scalars().all()
            sap_payments_map = {str(p.payment_id): p for p in sap_payments}

            if not sap_payments_map:
                return

            customer_names = {p["customer_short_name"] for p in identified_payments_list}
            customers_query = select(Customers.customer_id, Customers.short_name).where(Customers.short_name.in_(customer_names))
            customer_rows = self.session.execute(customers_query).all()
            customers_map = {short_name: customer_id for customer_id, short_name in customer_rows}

            tax_percentages = {
                float(p["tax_percentage"])
                for p in identified_payments_list
                if p.get("tax_percentage")
            }

            taxes_query = select(CatTaxes.cat_tax_id, CatTaxes.tax_percentage).where(CatTaxes.tax_percentage.in_(tax_percentages))
            tax_rows = self.session.execute(taxes_query).all()
            taxes_map = {float(tax_percentage): cat_tax_id for cat_tax_id, tax_percentage in tax_rows}

            formapago_short_names = {p["cat_formapago_sat"] for p in identified_payments_list if p.get("cat_formapago_sat")}
            concept_payment_descriptions = {p["cat_concept_payment"] for p in identified_payments_list if p.get("cat_concept_payment")}

            formapago_query = select(CatFormaPagoSat.short_name, CatFormaPagoSat.cat_formapago_sat_id).where(
                CatFormaPagoSat.short_name.in_(formapago_short_names)
            )
            formapago_rows = self.session.execute(formapago_query).all()
            formapago_map = {short_name: cat_formapago_sat_id for short_name, cat_formapago_sat_id in formapago_rows}

            concept_payment_query = select(ConceptPayment.short_name, ConceptPayment.cat_concept_payment_id).where(
                ConceptPayment.short_name.in_(concept_payment_descriptions)
            )
            concept_payment_rows = self.session.execute(concept_payment_query).all()
            concept_payment_map = {description: cat_concept_payment_id for description, cat_concept_payment_id in concept_payment_rows}


            for identified_payment in identified_payments_list:
                payment_id = identified_payment.get("payment_id")
                customer_short_name = identified_payment.get("customer_short_name", "").strip()
                tax_percentage_str = identified_payment.get("tax_percentage", "0").strip()
                amount_str = identified_payment.get("payment_amount", "0").replace(",", "").strip()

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
                        payment.cat_formapago_sat_id = formapago_map.get(cat_formapago_sat)

                    cat_concept_payment = identified_payment.get("cat_concept_payment")
                    if cat_concept_payment:
                        payment.cat_concept_payment_id = concept_payment_map.get(cat_concept_payment)
                    self.session.add(payment)
                    
    def exist_payment_in_identified_payments(self, session, payment):
        payment_amount = str(Decimal(payment.total_amount)) if payment.total_amount else ""

        if isinstance(payment.payment_date, str):
            try:
                payment_date = datetime.strptime(payment.payment_date, "%Y-%m-%d %H:%M:%S").date()
            except ValueError:
                try:
                    payment_date = datetime.strptime(payment.payment_date, "%Y-%m-%d").date()
                except ValueError:
                    logger.error(f"Formato de fecha inválido: {payment.payment_date}")
                    return []
        elif isinstance(payment.payment_date, datetime):
            payment_date = payment.payment_date.date()
        else:
            payment_date = payment.payment_date

        ref_clean   = "".join((payment.description or "").strip().split()).upper()
        account_clean = (payment.bank_account or "").strip().lstrip("0")

        base_query = select(IdentifiedPayments).where(
            IdentifiedPayments.payment_amount == payment_amount,
            func.date(IdentifiedPayments.payment_date) == payment_date,
        )
        candidates = session.execute(base_query).scalars().all()

        matched = [
            row for row in candidates
            if (
                (account_clean == (row.bank_account or "").strip().lstrip("0")) and
                (
                    ref_clean == "".join((row.reference or "").strip().split()).upper()
                    or
                    ref_clean in "".join((row.reference or "").strip().split()).upper()
                )
            )
        ]
        return matched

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
        fecha_inicial = datetime.strptime(fecha_inicial, "%Y-%m-%d").date() if fecha_inicial else None
        fecha_final = datetime.strptime(fecha_final, "%Y-%m-%d").date() if fecha_final else None

        if fecha_inicial and fecha_final and fecha_final < fecha_inicial:
            return {"error": "El rango de fechas es inválido: la fecha final no puede ser menor que la fecha inicial."}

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
            .join(ContractInvoice, ContractInvoice.invoice_id == Invoice.invoice_id, isouter=True)
            .join(Contract, Contract.contract_id == ContractInvoice.contract_id, isouter=True)
            .join(ObjectStatus, Invoice.object_status_id == ObjectStatus.object_status_id)
            .join(CatStatus, ObjectStatus.cat_status_id == CatStatus.cat_status_id)
            .join(CatMonedaSat, Invoice.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id, isouter=True)
            .where(Invoice.object_status_id.in_(INVOICE_STATUSES))
            .where(Invoice.subsidiary_id == SUBSIDIARY_NACIONAL)
        )

        if company_ids:
            invoice_subquery = invoice_subquery.where(Invoice.company_id.in_(company_ids))
        if customers_ids:
            invoice_subquery = invoice_subquery.where(Invoice.customer_id.in_(customers_ids))

        invoice_alias = aliased(invoice_subquery.subquery(), name="inv")

        join_conditions = [
            invoice_alias.c.company_id == Payment.company_id,
            invoice_alias.c.invoice_tax_id == Payment.cat_tax_id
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
                Payment.cat_formapago_sat_id,
                CatFormaPagoSat.short_name.label("forma_pago"),
                Payment.cat_concept_payment_id,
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
            .join(CatFormaPagoSat, Payment.cat_formapago_sat_id == CatFormaPagoSat.cat_formapago_sat_id, isouter=True)
            .join(ConceptPayment, Payment.cat_concept_payment_id == ConceptPayment.cat_concept_payment_id, isouter=True)
            .join(CatMonedaSat, Payment.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id, isouter=True)
            .join(CatBankingInstitution, Payment.cat_banking_institution_id == CatBankingInstitution.cat_banking_institution_id, isouter=True)
            .join(ObjectStatus, Payment.object_status_id == ObjectStatus.object_status_id)
            .join(CatStatus, ObjectStatus.cat_status_id == CatStatus.cat_status_id)
            .outerjoin(invoice_alias, and_(*join_conditions))
            .where(Payment.object_status_id.in_(PAYMENT_STATUSES))
            .where(Payment.subsidiary_id == SUBSIDIARY_NACIONAL)
        )

        if company_ids:
            proposal_query = proposal_query.where(Payment.company_id.in_(company_ids))
        if customers_ids:
            proposal_query = proposal_query.where(Payment.customer_id.in_(customers_ids))
        if fecha_inicial:
            proposal_query = proposal_query.where(Payment.payment_date >= fecha_inicial)
        if fecha_final:
            proposal_query = proposal_query.where(Payment.payment_date <= fecha_final)
        if filters.payment_id:
            proposal_query = proposal_query.where(Payment.payment_id == filters.payment_id)

        raw_results = self.session.execute(proposal_query).fetchall()

        valid_results = [
            row for row in raw_results
            if row.invoice_id is not None and
            Decimal(str(row.payment_balance or 0)) > 0 and
            Decimal(str(row.invoice_balance or 0)) > 0
        ]

        if company_ids and not customers_ids:
            valid_results = [
                row for row in valid_results
                if row.customer_id == row.invoice_customer_id
            ]

        if filters.amount_init is not None and filters.amount_end is not None:
            amount_init = Decimal(str(filters.amount_init))
            amount_end = Decimal(str(filters.amount_end))

            if amount_end > amount_init:
                valid_results = [
                    row for row in valid_results
                    if row.moneda_short_name == row.moneda_invoice_short_name and
                    amount_init <= abs(
                        Decimal(str(row.payment_balance or 0)) - Decimal(str(row.invoice_balance or 0))
                    ) <= amount_end
                ]
            else:
                valid_results = [
                    row for row in valid_results
                    if row.moneda_short_name == row.moneda_invoice_short_name and
                    Decimal(str(row.payment_balance or 0)) == Decimal(str(row.invoice_balance or 0))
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
            Payment.cat_moneda_sat_id
        ).where(
            Payment.payment_id.in_(payments_ids)
        )
        payments = self.session.execute(query_payments).fetchall()
        payments = order_by_ids_originals(payments, 0, payments_ids)

        query_invoices = select(
            InvoiceFixData.formatted_folio,
            InvoiceFixData.invoice_id,
            Invoice.customer_id,
            Invoice.date_invoice,
            Invoice.subtotal,
            Invoice.total,
            Invoice.cat_moneda_sat_id
        ).join(
            Invoice, Invoice.invoice_id == InvoiceFixData.invoice_id
        ).where(
            InvoiceFixData.formatted_folio.in_(invoices_folios)
        )
        invoices = self.session.execute(query_invoices).fetchall()

        company_info_query = select(
            PaymentInvoice.payment_id,
            PaymentInvoice.invoice_id,
            InvoiceFixData.short_name.label("company_short_name"),
            InvoiceFixData.name.label("company_name")
        ).join(
            InvoiceFixData, InvoiceFixData.invoice_id == PaymentInvoice.invoice_id
        ).where(
            PaymentInvoice.payment_id.in_(payments_ids),
            PaymentInvoice.invoice_id.in_([i.invoice_id for i in invoices])
        )
        company_infos = self.session.execute(company_info_query).fetchall()

        company_map = {
            (ci.payment_id, ci.invoice_id): {
                "company_short_name": ci.company_short_name,
                "company_name": ci.company_name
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

        customer_query = select(
            Customers.name,
            Customers.short_name
        ).where(
            Customers.customer_id == customer_id
        )
        customer = self.session.execute(customer_query).fetchone()
        if not customer:
            return {"error": "No se encontró información del cliente."}

        currency_query = select(
            CatMonedaSat.cat_moneda_sat_id,
            CatMonedaSat.short_name
        ).where(
            CatMonedaSat.cat_moneda_sat_id.in_(
                set(p.cat_moneda_sat_id for p in payments) |
                set(i.cat_moneda_sat_id for i in invoices)
            )
        )
        currencies = self.session.execute(currency_query).fetchall()
        currency_map = {c.cat_moneda_sat_id: c.short_name for c in currencies}

        exchange_rate_query = select(
            PaymentInvoice.payment_id,
            PaymentInvoice.invoice_id,
            PaymentInvoice.exchange_rate
        ).where(
            PaymentInvoice.payment_id.in_(payments_ids),
            PaymentInvoice.invoice_id.in_([i.invoice_id for i in invoices])
        )
        exchange_rates = self.session.execute(exchange_rate_query).fetchall()
        exchange_rate_map = {(er.payment_id, er.invoice_id): er.exchange_rate for er in exchange_rates}

        relation_query = select(
            PaymentInvoice.payment_id,
            PaymentInvoice.invoice_id,
            PaymentInvoice.amount_related,
            PaymentInvoice.amount_total,
            PaymentInvoice.created_at.label("payment_date"),
            PaymentInvoice.payment_invoice_relation_date
        ).where(
            PaymentInvoice.payment_id.in_(payments_ids),
            PaymentInvoice.invoice_id.in_([i.invoice_id for i in invoices])
        )
        relations = self.session.execute(relation_query).fetchall()
        relation_map = {
            (r.payment_id, r.invoice_id): {
                "amount_related": float(r.amount_related or 0),
                "amount_total": float(r.amount_total or 0),
                "payment_aplication_date": r.payment_date.strftime("%Y-%m-%d") if r.payment_date else "---",
                "relation_date": r.payment_invoice_relation_date.strftime("%Y-%m-%d") if r.payment_invoice_relation_date else "---"
            }
            for r in relations
        }

        payments_list = []
        for p in payments:
            related_invoice_id = next((i.invoice_id for i in invoices if i.customer_id == p.customer_id), None)
            exchange_rate = exchange_rate_map.get((p.payment_id, related_invoice_id), 1.0)

            company_info = company_map.get((p.payment_id, related_invoice_id), {})

            payments_list.append({
                "payment_id": p.payment_id,
                "reference_bankfeed": p.reference_bankfeed,
                "moneda_payment": currency_map.get(p.cat_moneda_sat_id),
                "subtotal": float(p.subtotal_amount or 0),
                "total_amount": float(p.total_amount or 0),
                "payment_date": p.payment_date.strftime("%Y-%m-%d"),
                "exchange_rate": float(exchange_rate or 1.0),
                "company_name": company_info.get("company_name", "---")
            })

        invoices_list = []
        for i in invoices:
            key = next((k for k in relation_map if k[1] == i.invoice_id), None)
            relation_info = relation_map.get(key, {})
            amount_related = relation_info.get("amount_related", 0)
            amount_total = relation_info.get("amount_total", 0)
            relation_date = relation_info.get("relation_date", "---")
            payment_aplication_date = relation_info.get("payment_aplication_date", "---")

            invoices_list.append({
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
            })

        contract_query = select(
            ContractInvoice.invoice_id,
            Contract.short_name.label("contract_short_name")
        ).join(
            Contract, Contract.contract_id == ContractInvoice.contract_id
        ).where(
            ContractInvoice.invoice_id.in_([i['invoice_id'] for i in invoices_list])
        )
        contracts = self.session.execute(contract_query).fetchall()
        contract_map = {c.invoice_id: c.contract_short_name for c in contracts}

        for invoice in invoices_list:
            invoice['contract_short_name'] = contract_map.get(invoice['invoice_id'])

        promissory_notes_query = select(
            PromissoryNote.promissory_note_id,
            PromissoryNote.promissory_note_type_id,
            InvoiceFixData.formatted_folio,
            func.coalesce(InvoicePromissoryNote.related_amount, 0).label("related_amount")
        ).join(
            InvoicePromissoryNote, InvoicePromissoryNote.promissory_note_id == PromissoryNote.promissory_note_id
        ).join(
            InvoiceFixData, InvoiceFixData.invoice_id == InvoicePromissoryNote.invoice_id
        ).where(
            InvoiceFixData.formatted_folio.in_(invoices_folios)
        )
        promissory_notes = self.session.execute(promissory_notes_query).fetchall()

        promissory_note_type_ids = {p.promissory_note_type_id for p in promissory_notes}

        promissory_note_type_query = select(
            PromissoryNoteType.promissory_note_type_id,
            PromissoryNoteType.name,
            PromissoryNoteType.short_name
        ).where(
            PromissoryNoteType.promissory_note_type_id.in_(promissory_note_type_ids)
        )
        promissory_note_types = self.session.execute(promissory_note_type_query).fetchall()

        promissory_note_type_map = {
            p.promissory_note_type_id: {
                "name": p.name,
                "short_name": p.short_name
            }
            for p in promissory_note_types
        }

        promissory_notes_list = []
        for p in promissory_notes:
            note_type = promissory_note_type_map.get(p.promissory_note_type_id, {"name": None, "short_name": None})
            promissory_notes_list.append({
                "promissory_note_id": p.promissory_note_id,
                "formatted_folio": p.formatted_folio,
                "promissory_note_type": note_type["name"],
                "promissory_note_type_short_name": note_type["short_name"],
                "related_amount": float(p.related_amount)
            })

        response = {
            "data": {
                "customer_id": customer_id,
                "customer_name": customer.name,
                "customer_short_name": customer.short_name,
                "payments": payments_list,
                "invoices": invoices_list,
                "promissory_notes": promissory_notes_list
            }
        }

        return response

    def get_related_payment_ids(self):
        query = (
            select(IdentifiedPayments.payment_id)
            .join(Payment, Payment.payment_id == IdentifiedPayments.payment_id)
            .where(
                IdentifiedPayments.payment_id.isnot(None),
                Payment.customer_id.isnot(None)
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
    
    def assign_payment_id_to_first_identified(self, payment_id, identified_payments_list, updated_by_email: str):
        for identified in identified_payments_list:
            if not identified.payment_id:
                identified.payment_id = payment_id,
                identified.updated_by = updated_by_email
                identified.updated_at = datetime.now()
                self.session.add(identified)
                break

    def update_formapago_concept_payment(self, identified_payments_list, updated_by):
        if not identified_payments_list:
            return []

        payment_ids = [
            p.get("identified_payment_id") for p in identified_payments_list
            if p.get("identified_payment_id")
        ]

        payments = self.session.execute(
            select(Payment).where(Payment.payment_id.in_(payment_ids))
        ).scalars().all()
        payments_map = {str(p.payment_id): p for p in payments}

        identified_payments = self.session.execute(
            select(IdentifiedPayments).where(IdentifiedPayments.payment_id.in_(payment_ids))
        ).scalars().all()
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
        balance=None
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


class PaymentComplementRepository:

    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
        self.logger = logging.getLogger(__name__)

    def stringify_dict_items(self, data):
        if isinstance(data, dict):
            return {k: self.stringify_dict_items(v) for k, v in data.items()}
        elif isinstance(data, (list, tuple, set)):
            return type(data)(self.stringify_dict_items(item) for item in data)
        else:
            return str(data)

    def get_next_payment_supplement_complement_pay_id(self):
        try:
            result = self.session_manager.session.execute(
                text('SELECT nextval(\'"BILLING-COLLECT"."PAYMENT_SUPPLEMENT_COMPLEMENT_COUNTER"\');')
            )
            next_val = result.fetchone()[0]
            return next_val
        except Exception as e:
            self.logger.error(f"Unexpected error at get_next_payment_supplement_complement_pay_id: {str(e)}")
            return None

    def get_next_payment_supplement_group_number(self):
        try:
            result = self.session_manager.session.execute(
                text('SELECT nextval(\'"BILLING-COLLECT"."PAYMENT_SUPPLEMENT_GROUP_COUNTER"\');')
            )
            next_val = result.fetchone()[0]
            return next_val
        except Exception as e:
            self.logger.error(f"Unexpected error at get_next_payment_supplement_group_number: {str(e)}")
            return None

    def get_next_tracking_folio_electronic_postmark(self):
        try:
            result = self.session_manager.session.execute(
                text('SELECT nextval(\'"BILLING-COLLECT"."SEQ_ELECTRONIC_POSTMARK"\');')
            )
            next_val = result.fetchone()[0]
            return next_val
        except Exception as e:
            logger.error(f"Unexpected error at get_next_tracking_folio_electronic_postmark: {str(e)}")
            return None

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

            start_complement_if_folio = filters.get("start_complement_if_folio", None)
            end_complement_if_folio = filters.get("end_complement_if_folio", None)

            currencies = filters.get("currencies", None)

            bill_id = filters.get("bill_id", None)

            complement_id = filters.get("complement_id", None)

            if start_date is not None:
                start_date = datetime.strptime(start_date, "%Y-%m-%dT%H:%M:%S.%fZ").date()

            if end_date is not None:
                end_date = datetime.strptime(end_date, "%Y-%m-%dT%H:%M:%S.%fZ").date()

            if companies is not None and customers is None and start_date is None and end_date is None and start_bill_folio is None and end_bill_folio is None and start_rep_folio is None and end_rep_folio is None and currencies is None and bill_id is None and complement_id is None and start_complement_if_folio is None and end_complement_if_folio is None:
                return []
            
            ElectronicPostmarkInvoice = aliased(ElectronicPostmark)

            RelatedPaymentSupplement = aliased(PaymentSupplement)
            RelatedPaymentSupplementFixedData = aliased(PaymentSupplementFixedData)

            query = (
                select(
                    PaymentSupplement.payment_supplement_id.label("id"),
                    PaymentSupplement.payment_currency,
                    PaymentSupplement.folio,
                    PaymentSupplement.created_at,
                    PaymentSupplementFixedData.pago_fecha_pago,
                    PaymentSupplementFixedData.formatted_folio.label("folio_rep"),
                    Company.name.label("company"),
                    Company.company_id,
                    Customers.long_name.label("customer"),
                    Customers.short_name.label("customer_short_name"),
                    Customers.customer_id,
                    CatStatus.name.label("status"),
                    Subsidiaries.name.label("subsidiary_name"),
                    Subsidiaries.subsidiary_id,
                    ElectronicPostmark.electronic_postmark_id,
                    ElectronicPostmark.tracking_folio.label("complement_if_folio"),
                    ElectronicPostmark.uuid_postmark.label("complement_uuid_sat"),
                    ElectronicPostmarkInvoice.uuid_postmark.label("bill_uuid_sat"),
                    InvoiceFixData.formatted_folio.label("bill_if_folio"),
                    RelatedPaymentSupplementFixedData.formatted_folio.label("related_payment_supplement_formated_folio"),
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
                ).join(
                    CfdisRelationship, CfdisRelationship.related_document_id == PaymentSupplement.payment_supplement_id, isouter=True
                ).join(
                    RelatedPaymentSupplement, RelatedPaymentSupplement.payment_supplement_id == CfdisRelationship.document_id, isouter=True
                ).join(
                    RelatedPaymentSupplementFixedData, RelatedPaymentSupplementFixedData.payment_supplement_id == RelatedPaymentSupplement.payment_supplement_id, isouter=True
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

            if start_complement_if_folio is not None and end_complement_if_folio is not None:
                query = query.where(ElectronicPostmark.tracking_folio.between(start_complement_if_folio, end_complement_if_folio))

            if currencies is not None:
                query = query.where(PaymentSupplement.payment_currency.in_(currencies))

            if bill_id is not None:
                query = query.where(ElectronicPostmarkInvoice.uuid_postmark == bill_id)

            if complement_id is not None:
                query = query.where(ElectronicPostmark.uuid_postmark == complement_id)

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

            paymentSupplementCanceladoStatus = PaymentSupplementStatus.CANCELADO.value
            paymentSupplementEnvCancelacionStatus = PaymentSupplementStatus.ENV_CANCELACION.value

            for invoice_id in invoice_ids:
                foundInvoice = self.session_manager.session.query(Invoice).filter(Invoice.invoice_id == invoice_id).one_or_none()
                if foundInvoice is None:
                    return {"error": f"Invoice with id {invoice_id} not found"}
                foundInvoice.cat_metodopago_sat_id = PPD_cat_metodopago_sat_id
                foundInvoice.updated_at = pendulum.now(TZ)

                # foundPaymentSupplementDoctoRel = self.session_manager.session.query(
                #     PaymentSupplementDoctoRel.payment_supplement_docto_rel_id,
                #     PaymentSupplementDoctoRel.payment_supplement_complement_id,
                #     PaymentSupplementDoctoRel.payment_supplement_id,
                #     PaymentSupplementDoctoRel.invoice_id,
                #     PaymentSupplement.object_status_id.label("payment_supplement_object_status_id"),
                # ).join(
                #     PaymentSupplement, PaymentSupplement.payment_supplement_id == PaymentSupplementDoctoRel.payment_supplement_id, isouter=True
                # ).filter(PaymentSupplementDoctoRel.invoice_id == invoice_id).one_or_none()

                # if foundPaymentSupplementDoctoRel.payment_supplement_id is not None:
                #     return {"error": f"Invoice with id {invoice_id} is already related to a Payment Supplement"}

                self.session_manager.session.add(foundInvoice)
            return random.randint(1, 1000)
        except Exception as e:
            self.logger.error(f"\nError at update_invoices_ppd: {str(e)}\n")
            return {"error": str(e)}

    def internal_cancelation_payment_complement(self, id):
        try:
            CANCELADO_object_status_id = PaymentSupplementStatus.CANCELADO.value
            CREADO_object_status_id = PaymentSupplementStatus.CREADO.value

            foundPayment = self.session_manager.session.query(
                PaymentSupplement,
                PaymentSupplementFixedData,
                PaymentSupplementTotalTaxes,
                PaymentSupplementDataBanking,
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

            if not foundPaymentSupplement.payment_amount or foundPaymentSupplement.payment_amount is None:
                return {"error": f"Payment Supplement with id {id} has no payment amount"}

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
                total_base_iva_exento=foundPaymentSupplementTotalTaxes.total_base_iva_exento,
                total_impuesto_iva_cero=foundPaymentSupplementTotalTaxes.total_impuesto_iva_cero,
                total_base_iva_cero=foundPaymentSupplementTotalTaxes.total_base_iva_cero,
                total_impuesto_iva_8=foundPaymentSupplementTotalTaxes.total_impuesto_iva_8,
                total_base_iva_8=foundPaymentSupplementTotalTaxes.total_base_iva_8,
                total_impuesto_iva_16=foundPaymentSupplementTotalTaxes.total_impuesto_iva_16,
                total_base_iva_16=foundPaymentSupplementTotalTaxes.total_base_iva_16,
                total_retenciones_ieps=foundPaymentSupplementTotalTaxes.total_retenciones_ieps,
                total_retenciones_isr=foundPaymentSupplementTotalTaxes.total_retenciones_isr,
                total_retenciones_iva=foundPaymentSupplementTotalTaxes.total_retenciones_iva,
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
                    pay_id=self.get_next_payment_supplement_complement_pay_id(),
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
                CatMonedaSat.short_name.label("currency_short_name"),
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
                    PaymentSupplementDoctoRel.importe_pagado,
                    Invoice.subtotal,
                    Invoice.total,
                    Invoice.date_invoice,
                    Invoice.exchange_rate,
                    Customers.name.label("customer_name"),
                    Customers.short_name.label("customer_short_name"),
                    Invoice.iva_amount,
                    InvoiceFixData.formatted_folio.label("invoice_folio"),
                    CatStatus.name.label("status"),
                    CatMonedaSat.short_name.label("currency"),
                    Subsidiaries.name.label("subsidiary_name"),
                    ElectronicPostmark.uuid_postmark.label("invoice_uuid_sat"),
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
                ).join(
                    Customers, Customers.customer_id == Invoice.customer_id, isouter=True
                ).join(
                    ElectronicPostmark, ElectronicPostmark.cfdi_id == Invoice.invoice_id, isouter=True
                ).filter(
                    PaymentSupplementDoctoRel.payment_supplement_complement_id == paymentSupplementComplement.payment_supplement_complement_id
                ).distinct(
                    Invoice.invoice_id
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

    def get_supplements_for_cancelation_with_substitution(self, selectedSupplement, dates):
        try:
            supplementCompanyId = selectedSupplement.get("company_id", None)
            supplementCustomerId = selectedSupplement.get("customer_id", None)
            supplementSubsidiaryId = selectedSupplement.get("subsidiary_id", None)

            if supplementCompanyId is None or supplementCustomerId is None or supplementSubsidiaryId is None:
                return {"error": f"Company, Customer or Subsidiary not found in selected supplement"}

            start_date = dates.get("start_date", None)
            end_date = dates.get("end_date", None)

            if start_date is not None:
                start_date = datetime.strptime(start_date, "%Y-%m-%dT%H:%M:%S.%fZ").date()

            if end_date is not None:
                end_date = datetime.strptime(end_date, "%Y-%m-%dT%H:%M:%S.%fZ").date()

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
                    Customers.short_name.label("customer_short_name"),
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
            ).filter(
                PaymentSupplementFixedData.company_id == supplementCompanyId,
                PaymentSupplementFixedData.customer_id == supplementCustomerId,
                PaymentSupplement.subsidiary_id == supplementSubsidiaryId,
                PaymentSupplement.object_status_id == PaymentSupplementStatus.TIMBRADO.value,
            )

            if start_date is not None and end_date is not None:
                query = query.where(PaymentSupplementFixedData.pago_fecha_pago.between(start_date, end_date))

            if start_date is not None and end_date is None:
                query = query.where(PaymentSupplementFixedData.pago_fecha_pago >= start_date)

            allValidSupplements = self.session_manager.session.exec(query).all()

            return allValidSupplements
        except Exception as e:
            self.logger.error(f"\nError at get_supplements_for_cancelation_with_substitution: {str(e)}\n")
            return {"error": str(e)}

    def cancelation_request_without_substitution(self, payment_supplement_id, context):
        try:
            ENV_CANCELACION_object_status_id = PaymentSupplementStatus.ENV_CANCELACION.value

            foundPaymentSupplement = self.session_manager.session.query(PaymentSupplement).filter(PaymentSupplement.payment_supplement_id == payment_supplement_id).one_or_none()

            if foundPaymentSupplement is None:
                return {"error": f"Payment Supplement with id {payment_supplement_id} not found"}

            foundPaymentSupplement.object_status_id = ENV_CANCELACION_object_status_id
            foundPaymentSupplement.updated_at = pendulum.now(TZ)

            self.session_manager.session.add(foundPaymentSupplement)

            return 1
        except Exception as e:
            self.logger.error(f"\nError at cancelation_request_without_substitution: {str(e)}\n")
            return {"error": str(e)}

    def cancelation_request_with_substitution(self, payment_supplement_id, subsitute_payment_supplement_id, context):
        try:
            ENV_CANCELACION_object_status_id = PaymentSupplementStatus.ENV_CANCELACION.value
            PENDIENTE_DE_TIMBRAR_object_status_id = PaymentSupplementStatus.PENDIENTE_DE_TIMBRAR.value
            GENERICO_ACTIVO_object_status_id = Generico.ACTIVO.value

            COMPLEMENTO_DE_PAGO_cat_document_type_id = CatDocumentTypes.COMPLEMENTO_DE_PAGO.value

            foundPaymentSupplement = self.session_manager.session.query(PaymentSupplement).filter(PaymentSupplement.payment_supplement_id == payment_supplement_id).one_or_none()

            if foundPaymentSupplement is None:
                return {"error": f"Payment Supplement with id {payment_supplement_id} not found"}

            foundSubstitutePaymentSupplement = self.session_manager.session.query(PaymentSupplement).filter(PaymentSupplement.payment_supplement_id == subsitute_payment_supplement_id).one_or_none()

            if foundSubstitutePaymentSupplement is None:
                return {"error": f"Substitute Payment Supplement with id {subsitute_payment_supplement_id} not found"}

            foundPaymentSupplement.object_status_id = ENV_CANCELACION_object_status_id
            foundPaymentSupplement.updated_at = pendulum.now(TZ)

            foundSubstitutePaymentSupplement.updated_at = pendulum.now(TZ)

            newCFDIRelationship = CfdisRelationship(
                cfdi_relationship_id=uuid7(),
                document_id=foundSubstitutePaymentSupplement.payment_supplement_id,
                related_document_id=foundPaymentSupplement.payment_supplement_id,
                cat_document_type_id=COMPLEMENTO_DE_PAGO_cat_document_type_id,
                date=pendulum.now(TZ),
                object_status_id=GENERICO_ACTIVO_object_status_id,
                is_cancellation=True,
                created_by=context.get("email", None),
            )

            self.session_manager.session.add(newCFDIRelationship)
            self.session_manager.session.add(foundPaymentSupplement)
            self.session_manager.session.add(foundSubstitutePaymentSupplement)

            return 1
        except Exception as e:
            self.logger.error(f"\nError at cancelation_request_with_substitution: {str(e)}\n")
            return {"error": str(e)}

    def create_payment_supplement(self, payments, customer_id, subsidiary_id, company_id, context):
        try:
            foundCustomer = self.session_manager.session.query(
                Customers.customer_id,
                Customers.short_name,
                Customers.name,
                Customers.long_name,
                Customers.rfc,
                Customers.zip_code,
                Customers.sap_reference,
                Customers.cie_sap,
                Customers.subsidiary_id,
                Customers.cat_customer_classification_id,
                Customers.customer_diamond,
                Customers.customer_number,
                Customers.object_status_id,
                CatRegimenfiscalSat.regimenfiscal_sat,
            ).join(
                CustomerNamesPreferences, CustomerNamesPreferences.customer_id == Customers.customer_id, isouter=True
            ).join(
                CustomerNames, CustomerNames.customer_name_id == CustomerNamesPreferences.customer_name_id, isouter=True
            ).join(
                CustomerNameRegimenFiscal, CustomerNameRegimenFiscal.customer_name_id == CustomerNames.customer_name_id, isouter=True
            ).join(
                CatRegimenfiscalSat, CatRegimenfiscalSat.cat_regimenfiscal_sat_id == CustomerNameRegimenFiscal.cat_regimenfiscal_sat_id, isouter=True
            ).filter(Customers.customer_id == customer_id,CustomerNamesPreferences.subsidiary_id == subsidiary_id, )

            print(foundCustomer)

            foundCustomer = foundCustomer.one_or_none()
            if foundCustomer is None:
                return {"error": f"Customer with id {customer_id} not found"}

            foundSubsidiary = self.session_manager.session.query(
                Subsidiaries
            ).filter(Subsidiaries.subsidiary_id == subsidiary_id).one_or_none()
            if foundSubsidiary is None:
                return {"error": f"Subsidiary with id {subsidiary_id} not found"}

            foundCompany = self.session_manager.session.query(
                Company.company_id,
                Company.zip_code,
                Company.ri,
                CompanyNames.rfc,
                CatRegimenfiscalSat.regimenfiscal_sat,
            ).join(
                CompanyNames, CompanyNames.company_id == Company.company_id, isouter=True
            ).join(
                CompanyNamesRegimen, CompanyNamesRegimen.company_name_id == CompanyNames.company_name_id, isouter=True
            ).join(
                CatRegimenfiscalSat, CatRegimenfiscalSat.cat_regimenfiscal_sat_id == CompanyNamesRegimen.cat_regimenfiscal_sat_id, isouter=True
            ).filter(Company.company_id == company_id).one_or_none()
            if foundCompany is None:
                return {"error": f"Company with id {company_id} not found"}

            lastPaymentId = payments[len(payments) - 1].get("payment_id", None)

            if lastPaymentId is None:
                return {"error": f"Payment ID not found in last payment"}

            foundLastPayment = self.session_manager.session.query(
                Payment.payment_id,
                Payment.total_amount,
                BankDeposit.total_amount.label("bank_deposit_total_amount"),
                BankDeposit.exchange_type,
                BankDeposit.operation_number,
                BankDeposit.cat_formapago_sat_id,
                BankDeposit.cat_banking_institution_id,
                BankDeposit.bank_link,
                BankDeposit.bank_account,
                BankDeposit.created_at.label("bank_deposit_created_at"),
                CatFormaPagoSat.formapago_sat.label("forma_pago"),
                CatMonedaSat.cat_moneda_sat_id.label("curreny_id"),
                CatMonedaSat.short_name.label("currency_short_name"),
            ).join(
                BankDeposit, BankDeposit.bank_deposit_id == Payment.bank_deposit_id, isouter=True
            ).join(
                CatFormaPagoSat, CatFormaPagoSat.cat_formapago_sat_id == Payment.cat_formapago_sat_id, isouter=True
            ).join(
                CatMonedaSat, CatMonedaSat.cat_moneda_sat_id == Payment.cat_moneda_sat_id, isouter=True
            ).filter(Payment.payment_id == lastPaymentId).one_or_none()

            if foundLastPayment is None:
                return {"error": f"Payment with id {lastPaymentId} not found"}

            if foundLastPayment.bank_deposit_total_amount is None:
                return {"error": f"Bank Deposit Total Amount is zero or missing in Last Payment with id {lastPaymentId}"}

            lastPaymentInvoices = payments[len(payments) - 1].get("invoices_ids", None)
            if lastPaymentInvoices is None:
                return {"error": f"Payment Invoices not found in last payment"}

            lastInvoiceId = lastPaymentInvoices[len(lastPaymentInvoices) - 1].get("invoice_id", None)
            if lastInvoiceId is None:
                return {"error": f"Invoice ID not found in last payment"}

            foundLastInvoice = self.session_manager.session.query(
                Invoice.invoice_id,
                Invoice.subsidiary_id,
                Invoice.company_id,
                Invoice.customer_id,
                Invoice.iva_amount,
                Invoice.total,
                Invoice.subtotal,
                Invoice.date_invoice,
                Invoice.cat_moneda_sat_id,
                InvoiceFixData.formatted_folio.label("invoice_folio"),
                InvoiceFixData.customer_address_id,
                InvoiceFixData.customer_name_id,
                CustomerAddress.zip_code,
                CustomerNames.rfc
            ).join(
                InvoiceFixData, Invoice.invoice_id == InvoiceFixData.invoice_id, isouter=True
            ).join(
                CustomerAddress, CustomerAddress.customer_address_id == InvoiceFixData.customer_address_id, isouter=True
            ).join(
                CustomerNames, CustomerNames.customer_name_id == InvoiceFixData.customer_name_id, isouter=True
            ).filter(Invoice.invoice_id == lastInvoiceId).one_or_none()

            if foundLastInvoice is None:
                return {"error": f"Last invoice with id {lastInvoiceId} not found"}

            foundLastPaymentInvoice = self.session_manager.session.query(
                PaymentInvoice
            ).filter(
                PaymentInvoice.payment_id == lastPaymentId,
                PaymentInvoice.invoice_id == lastInvoiceId,
            ).one_or_none()

            if foundLastPaymentInvoice is None:
                return {"error": f"Payment Invoice with payment_id {lastPaymentId} and invoice_id {lastInvoiceId} not found"}

            foundCatInvoiceOuterId = self.session_manager.session.query(
                CatInvoicesOuterId.cat_invoice_outer_id_id
            ).filter(
                CatInvoicesOuterId.company_id == company_id,
                CatInvoicesOuterId.customer_id == customer_id,
            ).one_or_none()

            if foundCatInvoiceOuterId is not None:
                foundCatInvoiceOuterId = foundCatInvoiceOuterId.cat_invoice_outer_id_id

            foundSubsidiariesCompanies = self.session_manager.session.query(
                SubsidiaryCompanies
            ).filter(
                SubsidiaryCompanies.subsidiary_id == subsidiary_id,
                SubsidiaryCompanies.company_id == company_id,
            ).one_or_none()
            if foundSubsidiariesCompanies is None:
                return {"error": f"Subsidiary Companies with id {subsidiary_id} and {company_id} not found"}

            json_data = {
                "payment_supplement_complements": [],
                "payment_supplement_total_taxes": None,
                "payment_supplement_fixed_data": None,
                "payment_supplement_data_banking": None,
                "payment_supplement": None,
                "payment_supplement_group": None,
            }

            created_by_email = context.get("email", None)
            if created_by_email is None:
                raise Exception("Email not found in context")

            new_payment_supplement_id = uuid7()

            def getCustomerSATInfo(customer, company):
                if customer.rfc == "XAXX010101000":
                    return [company.regimenfiscal_sat, company.zip_code]
                return [customer.regimenfiscal_sat, customer.zip_code]

            regimen_fiscal_receptor, domicilio_fiscal_receptor = getCustomerSATInfo(foundCustomer, foundCompany)

            if regimen_fiscal_receptor is None or domicilio_fiscal_receptor is None:
                return {"error": f"Customer SAT Info not found in Customer with id {customer_id} and Company with id {company_id}"}
            
            IVA0CatTaxesId = CatTaxesIds.IVA0.value
            IVA8CatTaxesId = CatTaxesIds.IVA8.value
            IVA16CatTaxesId = CatTaxesIds.IVA16.value

            PaymentSupplementDocumentType = CatDocumentTypes.COMPLEMENTO_DE_PAGO.value

            new_payment_supplement_data_banking = PaymentSupplementDataBanking(
                payment_supplement_data_banking_id=uuid7(),
                cat_banking_institution_id=foundLastPayment.cat_banking_institution_id or None,
                pago_cta_ordenante=foundLastPayment.bank_link or None,
                pago_cta_beneficiario=foundLastPayment.bank_account or None,
                created_by=created_by_email,
                created_at=pendulum.now(TZ)
                # PROPIEDADES PENDIENTES
            )

            new_payment_supplement = PaymentSupplement(
                payment_supplement_id=new_payment_supplement_id,
                payment_supplement_data_banking_id=new_payment_supplement_data_banking.payment_supplement_data_banking_id,
                folio=None, #SE OBTENDRA CUANDO SE TIMBRE
                subsidiary_id=subsidiary_id,
                payment_id=foundLastPayment.payment_id or None, 
                object_status_id=PaymentSupplementStatus.CREADO.value,
                payment_supplement_year=pendulum.now(TZ).year,
                payment_operation_number=foundLastPayment.operation_number or None,
                payment_amount=foundLastPayment.total_amount,
                # payment_amount=foundLastPaymentInvoice.amount_total, #SUGERENCIA
                payment_exchange_rate=foundLastPayment.exchange_type,
                payment_currency=foundLastPayment.currency_short_name or None,
                cat_moneda_sat_id=foundLastPayment.curreny_id or None,
                payment_forma_pago=foundLastPayment.forma_pago or None,
                cat_formapago_sat_id=foundLastPayment.cat_formapago_sat_id or None,
                created_by=created_by_email,
                created_at=pendulum.now(TZ)
            )

            new_payment_supplement_fixed_data = PaymentSupplementFixedData(
                payment_supplement_fixed_data_id=uuid7(),
                payment_supplement_id=new_payment_supplement_id,
                formatted_folio=None, #SE OBTENDRA CUANDO SE TIMBRE
                company_id=company_id,
                company_zip_code=foundCompany.zip_code or None,
                regimen_fiscal_emisor=foundCompany.regimenfiscal_sat or None,
                rfc_emisor_cuenta_ordenante=None, #SE VA A IR COMO NULL
                pago_fecha_pago=foundLastPayment.bank_deposit_created_at or None,
                rfc_receptor=foundLastInvoice.rfc or None,
                customer_id=customer_id,
                customer_name_id=foundLastInvoice.customer_name_id or None,
                customer_address_id=foundLastInvoice.customer_address_id or None,
                ri=foundCompany.ri or None,
                id_direccion_emision=foundSubsidiariesCompanies.id_direccion_emision_rp, #PENDIENTE DE VER DE DONDE SE OBTIENE propiedad pendiente en subsidiary companies                
                id_externo_receptor=foundCatInvoiceOuterId or foundCustomer.cie_sap,
                receptor_short_name=foundCustomer.short_name or None,
                receptor_name=foundCustomer.name or None,
                regimen_fiscal_receptor=regimen_fiscal_receptor,
                domicilio_fiscal_receptor=domicilio_fiscal_receptor,
                created_by=created_by_email,
                created_at=pendulum.now(TZ)
            )

            new_payment_supplement_total_taxes = PaymentSupplementTotalTaxes(
                payment_supplement_total_taxes_id=uuid7(),
                payment_supplement_id=new_payment_supplement_id,
                created_by=created_by_email,
                created_at=pendulum.now(TZ),
                total_base_iva_exento=0,
                total_impuesto_iva_cero=0,
                total_base_iva_cero=0,
                total_impuesto_iva_8=0,
                total_base_iva_8=0,
                total_impuesto_iva_16=0,
                total_base_iva_16=0,
                total_retenciones_ieps=0,
                total_retenciones_isr=0,
                total_retenciones_iva=0,
            )

            new_payment_supplement_group = PaymentSupplementGroup(
                payment_supplement_group_id=uuid7(),
                payment_supplement_id=new_payment_supplement_id,
                group_number=self.get_next_payment_supplement_group_number(),
                payment_id=foundLastPayment.payment_id or None,
                created_at=pendulum.now(TZ),
                created_by=created_by_email,
            )

            def addToTotalTaxes(cat_taxes_id, base, importe):
                str_cat_taxes_id = str(cat_taxes_id)

                if str_cat_taxes_id == IVA0CatTaxesId:
                    new_payment_supplement_total_taxes.total_base_iva_cero += base
                    new_payment_supplement_total_taxes.total_impuesto_iva_cero += importe
                elif str_cat_taxes_id == IVA8CatTaxesId:
                    new_payment_supplement_total_taxes.total_base_iva_8 += base
                    new_payment_supplement_total_taxes.total_impuesto_iva_8 += importe
                elif str_cat_taxes_id == IVA16CatTaxesId:
                    new_payment_supplement_total_taxes.total_base_iva_16 += base
                    new_payment_supplement_total_taxes.total_impuesto_iva_16 += importe

            def getAmountsFromTotalForTaxes(cat_taxes_id, total):
                if total is None:
                    raise Exception("Total amount is None at getAmountsFromTotalForTaxes")

                result = {
                    "base": 0,
                    "importe": 0
                }

                str_cat_taxes_id = str(cat_taxes_id)

                if str_cat_taxes_id == IVA0CatTaxesId:
                    result["base"] = Decimal(total)
                    result["importe"] = 0
                elif str_cat_taxes_id == IVA8CatTaxesId:
                    result["base"] = Decimal((total / 108) * 100)
                    result["importe"] = Decimal(total - result["base"])
                elif str_cat_taxes_id == IVA16CatTaxesId:
                    result["base"] = Decimal((total / 116) * 100)
                    result["importe"] = Decimal(total - result["base"])
                return result

            self.session_manager.session.add(new_payment_supplement_data_banking)
            self.session_manager.session.flush()
            self.session_manager.session.add(new_payment_supplement)
            self.session_manager.session.add(new_payment_supplement_fixed_data)
            self.session_manager.session.flush()
            self.session_manager.session.add(new_payment_supplement_group)

            json_data["payment_supplement"] = new_payment_supplement.model_dump(mode="json")
            json_data["payment_supplement_fixed_data"] = new_payment_supplement_fixed_data.model_dump(mode="json")
            json_data["payment_supplement_data_banking"] = new_payment_supplement_data_banking.model_dump(mode="json")
            json_data["payment_supplement_group"] = new_payment_supplement_group.model_dump(mode="json")

            for payment in payments:
                payment_id = payment.get("payment_id", None)
                if payment_id is None:
                    raise Exception("Payment ID not found in payment")

                BankDepositCatMonedaSat = aliased(CatMonedaSat)

                foundPayment = self.session_manager.session.query(
                        Payment.payment_id,
                        Payment.customer_id,
                        Payment.subsidiary_id,
                        Payment.company_id,
                        Payment.total_amount,
                        Payment.subtotal_amount,
                        Payment.cat_tax_id,
                        Payment.tax_amount,
                        Payment.financial_expense,
                        Payment.retention,
                        Payment.bank_account,
                        Payment.bank_link,
                        Payment.serial_number,
                        Payment.description,
                        Payment.cat_formapago_sat_id,
                        Payment.cat_banking_institution_id,
                        Payment.cat_moneda_sat_id,
                        Payment.customers_reference_key,
                        Payment.reference_bankfeed,
                        Payment.object_status_id,
                        Payment.payment_date,
                        Payment.financial_expense_apply,
                        Payment.bank_deposit_id,
                        Payment.cat_concept_payment_id,
                        BankDeposit.total_amount.label("bank_deposit_total_amount"),
                        BankDeposit.cat_moneda_sat_id.label("bank_deposit_cat_moneda_sat_id"), 
                        BankDeposit.exchange_type,
                        BankDeposit.operation_number,
                        BankDeposit.bank_deposit_date,
                        CatFormaPagoSat.formapago_sat.label("forma_pago"),
                        CatMonedaSat.short_name.label("currency_short_name"),
                        BankDepositCatMonedaSat.short_name.label("bank_deposit_currency_short_name"),
                    ).join(
                        BankDeposit, BankDeposit.bank_deposit_id == Payment.bank_deposit_id, isouter=True
                    ).join(
                        CatFormaPagoSat, CatFormaPagoSat.cat_formapago_sat_id == Payment.cat_formapago_sat_id, isouter=True
                    ).join(
                        CatMonedaSat, CatMonedaSat.cat_moneda_sat_id == Payment.cat_moneda_sat_id, isouter=True
                    ).join(
                        BankDepositCatMonedaSat, BankDepositCatMonedaSat.cat_moneda_sat_id == BankDeposit.cat_moneda_sat_id, isouter=True
                    ).filter(
                        Payment.payment_id == payment_id
                    ).one_or_none()
                if foundPayment is None:
                    raise Exception(f"Payment with id {payment_id} not found")

                payment_invoices = payment.get("invoices_ids")

                lastInvoiceId = payment_invoices[len(payment_invoices) - 1].get("invoice_id", None)
                if lastInvoiceId is None:
                    raise Exception(f"Invoice ID not found in last invoice in payment {payment_id}") 

                foundLastInvoice = self.session_manager.session.query(
                    Invoice,
                    CatTaxes.objeto_impuesto,
                ).join(
                    CatTaxes, CatTaxes.cat_tax_id == Invoice.iva_cat_taxes_id, isouter=True
                ).filter( Invoice.invoice_id == lastInvoiceId).one_or_none()
                if foundLastInvoice is None:
                    raise Exception(f"Invoice with id {lastInvoiceId} not found")
                
                foundPaymentInvoiceComplement = self.session_manager.session.query(
                    PaymentInvoice
                ).filter(
                    PaymentInvoice.payment_id == payment_id,
                    PaymentInvoice.invoice_id == lastInvoiceId,
                ).one_or_none()
                if foundPaymentInvoiceComplement is None:
                    raise Exception(f"Payment Invoice with payment_id {payment_id} and invoice_id {lastInvoiceId} not found")

                # NUEO METODO PARA CREACION DE COMPLEMENT TAXES

                new_payment_supplement_complement_taxes = PaymentSupplementTaxes(
                    payment_supplement_tax_id=uuid7(),
                    payment_supplement_id=new_payment_supplement_id,
                    cat_taxes_id=foundPayment.cat_tax_id or None,
                    created_by=created_by_email,
                    created_at= pendulum.now(TZ),
                    base=Decimal("0"),
                    importe=Decimal("0"),
                    codigo_multiple="TrasladoP"
                )

                new_payment_supplement_complement = PaymentSupplementComplement(
                    payment_supplement_complement_id=uuid7(),
                    payment_supplement_id=new_payment_supplement_id,
                    payment_supplement_data_banking_id=new_payment_supplement_data_banking.payment_supplement_data_banking_id,
                    payment_supplement_tax_id=new_payment_supplement_complement_taxes.payment_supplement_tax_id,
                    payment_id=foundPayment.payment_id or None,
                    payment_forma_pago=foundPayment.forma_pago or None,
                    cat_formapago_sat_id=foundPayment.cat_formapago_sat_id or None,
                    pago_fecha_pago=foundPayment.bank_deposit_date or foundPayment.payment_date,
                    payment_currency=foundPayment.bank_deposit_currency_short_name if foundSubsidiary.name == "NACIONAL" else foundPayment.currency_short_name,
                    payment_exchange_rate=foundPayment.exchange_type or None,
                    payment_pago_monto=foundPayment.total_amount,
                    payment_operation_number=foundPayment.operation_number or None,
                    payment_objeto_imp_dr=foundLastInvoice.objeto_impuesto or None,
                    pay_id=self.get_next_payment_supplement_complement_pay_id(),
                    created_by=created_by_email,
                    created_at=pendulum.now(TZ)
                )

                def addToComplementTaxes(base, importe):
                    if base is None:
                        base = Decimal("0")
                    if importe is None:
                        importe = Decimal("0")

                    new_payment_supplement_complement_taxes.base += Decimal(base)
                    new_payment_supplement_complement_taxes.importe += Decimal(importe)

                # addToTotalTaxes(foundPayment.cat_tax_id, new_payment_supplement_complement_taxes.base, new_payment_supplement_complement_taxes.importe)

                self.session_manager.session.add(new_payment_supplement_complement_taxes)
                self.session_manager.session.flush()
                self.session_manager.session.add(new_payment_supplement_complement)

                payment_supplement_complement_docto_rels = []

                for invoice in payment_invoices:
                    invoice_id = invoice.get("invoice_id", None)
                    if invoice_id is None:
                        raise Exception("Invoice ID not found in invoice")

                    invoice_valid_status = [
                        Facturas.PAGADA.value,
                        Facturas.PAGADA_PARCIALMENTE.value,
                    ]

                    foundInvoice = self.session_manager.session.query(
                        Invoice.invoice_id,
                        Invoice.subsidiary_id,
                        Invoice.customer_id,
                        Invoice.company_id,
                        Invoice.total,
                        Invoice.subtotal,
                        Invoice.iva_amount,
                        Invoice.cat_moneda_sat_id,
                        Invoice.cat_serie_id,
                        Invoice.cat_metodopago_sat_id,
                        Invoice.iva_cat_taxes_id,
                        Invoice.date_invoice,
                        Invoice.object_status_id,
                        Invoice.folio,
                        InvoiceFixData.formatted_folio.label("invoice_folio"),
                        CatSeries.short_name.label("serie"),
                        CatTaxes.objeto_impuesto,
                        CatMetodoPagoSat.short_name.label("metodo_pago"),
                        CatMonedaSat.short_name.label("currency_short_name"),
                        ElectronicPostmark.uuid_postmark.label("invoice_uuid_sat"),
                    ).join(
                        InvoiceFixData, InvoiceFixData.invoice_id == Invoice.invoice_id, isouter=True
                    ).join(
                        CatSeries, CatSeries.cat_serie_id == Invoice.cat_serie_id, isouter=True
                    ).join(
                        CatTaxes, CatTaxes.cat_tax_id == Invoice.iva_cat_taxes_id, isouter=True
                    ).join(
                        CatMetodoPagoSat, CatMetodoPagoSat.cat_metodopago_sat_id == Invoice.cat_metodopago_sat_id, isouter=True
                    ).join(
                        CatMonedaSat, CatMonedaSat.cat_moneda_sat_id == Invoice.cat_moneda_sat_id, isouter=True
                    ).join(
                        ElectronicPostmark, ElectronicPostmark.cfdi_id == Invoice.invoice_id, isouter=True
                    ).filter(
                        Invoice.invoice_id == invoice_id
                    ).one_or_none()
                    if foundInvoice is None:
                        raise Exception(f"Invoice with id {invoice_id} not found")

                    # VALIDACIONES DE LA FACTURA
                    if str(foundInvoice.cat_metodopago_sat_id) != CatMetodoPagoSatIds.PPD.value:
                        logger.info(f"Invoice with id {invoice_id} has a payment method different from PPD, skipping...")
                        continue

                    if str(foundInvoice.object_status_id) not in invoice_valid_status:
                        logger.info(f"Invoice with id {invoice_id} has a status different from PAGADA or PAGADA PARCIALMENTE, skipping...")
                        continue

                    foundPaymentInvoice = self.session_manager.session.query(
                        PaymentInvoice
                    ).filter(
                        PaymentInvoice.invoice_id == invoice_id,
                        PaymentInvoice.payment_id == payment_id
                    ).one_or_none()
                    if foundPaymentInvoice is None:
                        raise Exception(f"Payment Invoice with invoice_id: {invoice_id} and payment_id: {payment_id} not found")

                    allActiveDoctoRels = self.session_manager.session.query(
                        PaymentSupplementDoctoRel.parcialidad,
                        PaymentSupplementDoctoRel.importe_pagado,
                        PaymentSupplement.object_status_id
                    ).join(
                        PaymentSupplement, PaymentSupplement.payment_supplement_id == PaymentSupplementDoctoRel.payment_supplement_id, isouter=True
                    ).filter(
                        PaymentSupplementDoctoRel.invoice_id == invoice_id,
                        PaymentSupplement.object_status_id != PaymentSupplementStatus.CANCELADO.value,
                    ).all()

                    allActiveDoctoRelsForParcialidad = self.session_manager.session.query(
                        PaymentSupplementDoctoRel.parcialidad,
                        CatStatus.name.label("status")
                    ).join(
                        PaymentSupplement, PaymentSupplement.payment_supplement_id == PaymentSupplementDoctoRel.payment_supplement_id, isouter=True
                    ).join(
                        ObjectStatus, ObjectStatus.object_status_id == PaymentSupplement.object_status_id, isouter=True
                    ).join(
                        CatStatus, CatStatus.cat_status_id == ObjectStatus.cat_status_id, isouter=True
                    ).filter(
                        PaymentSupplementDoctoRel.invoice_id == invoice_id,
                        PaymentSupplement.object_status_id not in([PaymentSupplementStatus.CANCELADO.value, PaymentSupplementStatus.TIMBRADO.value, PaymentSupplementStatus.ENV_CANCELACION.value]),
                    ).all()

                    importe_saldo_anterior = Decimal(foundInvoice.total)

                    for doctoRel in allActiveDoctoRels:
                        importe_saldo_anterior = importe_saldo_anterior - Decimal(doctoRel.importe_pagado)

                    parcialidad = 1

                    if len(allActiveDoctoRelsForParcialidad) > 0:
                        parcialidad = len(allActiveDoctoRelsForParcialidad) + 1

                    equivalencia = 1

                    if foundInvoice.cat_moneda_sat_id != foundPayment.cat_moneda_sat_id and foundInvoice.currency_short_name != "MXN":
                        equivalencia = Decimal(foundPaymentInvoice.exchange_rate)

                    new_payment_supplement_doctorel_taxes = PaymentSupplementTaxes(
                        payment_supplement_tax_id=uuid7(),
                        payment_supplement_id=new_payment_supplement_id,
                        cat_taxes_id=foundInvoice.iva_cat_taxes_id or None,
                        created_by=created_by_email,
                        created_at= pendulum.now(TZ),
                        base=foundPaymentInvoice.amount_related,
                        importe=foundPaymentInvoice.amount_tax,
                        codigo_multiple="TrasladoDR"
                    )

                    new_payment_supplement_docto_rel = PaymentSupplementDoctoRel(
                        payment_supplement_docto_rel_id=uuid7(),
                        payment_supplement_complement_id=new_payment_supplement_complement.payment_supplement_complement_id,
                        payment_supplement_tax_id=new_payment_supplement_doctorel_taxes.payment_supplement_tax_id,
                        payment_supplement_id=new_payment_supplement_id,
                        invoice_id=foundInvoice.invoice_id or None,
                        folio=str(foundInvoice.folio).split(".")[0] or None,
                        serie=foundInvoice.serie or None,
                        objeto_impuesto=foundInvoice.objeto_impuesto or None,
                        equivalencia=equivalencia,
                        importe_saldo_insoluto=importe_saldo_anterior - Decimal(foundPaymentInvoice.amount_total), #PENDIENTE, SI TOMO AMOUNT_RELATED O AMOUNT_TOTAL
                        importe_pagado=foundPaymentInvoice.amount_total, #PENDIENTE, SI TOMO AMOUNT_RELATED O AMOUNT_TOTAL
                        importe_saldo_anterior=importe_saldo_anterior,
                        parcialidad=parcialidad,
                        metodo_pago=foundInvoice.metodo_pago or None,
                        cat_metodopago_sat_id=foundInvoice.cat_metodopago_sat_id,
                        moneda=foundInvoice.currency_short_name or None,
                        cat_moneda_sat_id=foundInvoice.cat_moneda_sat_id or None,
                        uuid_docto_rel=foundInvoice.invoice_uuid_sat or None,
                        created_by=created_by_email,
                        created_at=pendulum.now(TZ)
                    )

                    addToComplementTaxes(new_payment_supplement_doctorel_taxes.base, new_payment_supplement_doctorel_taxes.importe)

                    addToTotalTaxes(foundInvoice.iva_cat_taxes_id, new_payment_supplement_doctorel_taxes.base, new_payment_supplement_doctorel_taxes.importe)

                    self.session_manager.session.add(new_payment_supplement_doctorel_taxes)
                    self.session_manager.session.flush()
                    self.session_manager.session.add(new_payment_supplement_docto_rel)

                    dict_docto_rel = new_payment_supplement_docto_rel.model_dump(mode="json")
                    dict_docto_rel["payment_supplement_docto_rel_taxes"] = new_payment_supplement_doctorel_taxes.model_dump(mode="json")
                    payment_supplement_complement_docto_rels.append(dict_docto_rel)

                if len(payment_supplement_complement_docto_rels) == 0:
                    logger.info(f"No valid invoices found for payment with id {payment_id}")
                    continue

                self.session_manager.session.add(new_payment_supplement_complement_taxes)
                self.session_manager.session.flush()
                self.session_manager.session.add(new_payment_supplement_complement)

                dict_supplement_complement = new_payment_supplement_complement.model_dump(mode="json")
                dict_supplement_complement["payment_supplement_complement_taxes"] = new_payment_supplement_complement_taxes.model_dump(mode="json")
                dict_supplement_complement["payment_supplement_docto_rels"] = payment_supplement_complement_docto_rels
                json_data["payment_supplement_complements"].append(dict_supplement_complement)

            if len(json_data["payment_supplement_complements"]) == 0:
                raise Exception("No valid payment supplement created created")

            self.session_manager.session.add(new_payment_supplement_total_taxes)
            json_data["payment_supplement_total_taxes"] = new_payment_supplement_total_taxes.model_dump(mode="json")

            new_electronic_postmark = ElectronicPostmark(
                electronic_postmark_id=uuid7(),
                cfdi_id=new_payment_supplement_id,
                tracking_folio=self.get_next_tracking_folio_electronic_postmark(),
                cat_document_type_id=PaymentSupplementDocumentType,
                operation_type="ALTA"
            )

            self.session_manager.session.add(new_electronic_postmark)

            json_data["electronic_postmark"] = new_electronic_postmark.model_dump(mode="json")
            self.session_manager.session.commit()

            formatted_json_data = deep_type_to_string(json_data)

            json_data_final = self.stringify_dict_items(formatted_json_data)

            return json_data_final
        except Exception as e:
            self.logger.error(f"\nError at create_payment_supplement: {str(e)}\n")
            return {"error": str(e)}

    def update_payment_supplement_by_postmark(self, data, folio, email):
        try:
            payment_supplement_id = data.get("cfdi_id", None)
            if payment_supplement_id is None:
                return {"error": "CFDI ID not found in data"}
            tracking_folio = data.get("tracking_folio", None)
            if tracking_folio is None:
                return {"error": "Tracking Folio not found in data"}
            if folio is None:
                return {"error": "Folio not found in data"}
            if email is None:
                return {"error": "User/Email not found in data"}
            error_postmark = data.get("error", None)

            foundPaymentSupplementInstances = self.session_manager.session.query(
                PaymentSupplement,
                PaymentSupplementFixedData,
            ).join(
                PaymentSupplementFixedData, PaymentSupplementFixedData.payment_supplement_id == PaymentSupplement.payment_supplement_id, isouter=True
            ).filter(PaymentSupplement.payment_supplement_id == payment_supplement_id).one_or_none()

            if foundPaymentSupplementInstances is None:
                return {"error": f"Payment Supplement instances not found with payment supplement id {payment_supplement_id}"}

            [foundPaymentSupplement, foundPaymentSupplementFixedData] = foundPaymentSupplementInstances

            if foundPaymentSupplement is None:
                return {"error": f"Payment Supplement with id {payment_supplement_id} not found"}
            if foundPaymentSupplementFixedData is None:
                return {"error": f"Payment Supplement Fixed Data with payment supplement id {payment_supplement_id} not found"}

            foundPaymentSupplement.folio = tracking_folio
            foundPaymentSupplement.object_status_id = PaymentSupplementStatus.TIMBRADO if error_postmark is None else PaymentSupplementStatus.ERROR.value
            foundPaymentSupplement.updated_at = pendulum.now(TZ)
            foundPaymentSupplement.updated_by = email

            foundPaymentSupplementFixedData.formatted_folio = folio
            foundPaymentSupplementFixedData.updated_at = pendulum.now(TZ)
            foundPaymentSupplementFixedData.updated_by = email

            self.session_manager.session.add(foundPaymentSupplement)
            self.session_manager.session.add(foundPaymentSupplementFixedData)
            self.session_manager.session.commit()

            # data_to_send =AnswerElectronicDocument(
            #     electronic_postmark_id=postmarked.get("electronic_postmark_id"),
            #     document_name=postmarked.get("document_name"),
            #     folio=data_answer.get("folio", ""),
            #     serie=data_answer.get("serie", ""),
            #     document_type=str(document_type),
            #     send_date=postmarked.get("send_date"),
            #     last_answer_date=postmarked.get("last_answer_date"),
            #     cfdi_id=postmarked.get("cfdi_id"),
            #     cat_document_type_id=postmarked.get("cat_document_type_id"),
            #     uuid_postmark=postmarked.get("uuid_postmark"),
            #     postmark_date=postmarked.get("postmark_date"),
            #     postmark_backup_id=postmarked.get("postmark_backup_id"),
            #     postmark=postmarked.get("postmark"),
            #     tracking_folio=postmarked.get("tracking_folio"),
            #     country=postmarked.get("country"),
            #     operation_type=postmarked.get("operation_type"),
            #     error=postmarked.get("error")
            # )

            return 1
        except Exception as e:
            self.logger.error(f"\nError at update_payment_supplement_by_postmark: {str(e)}\n")
            return {"error": str(e)}