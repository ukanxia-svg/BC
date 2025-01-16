# from fastapi import Query
from decimal import Decimal
from math import ceil
from typing import List
from result import Ok, Err
import uuid
from sqlmodel import extract, or_, select, func, text, asc, desc, and_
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


class BankDepositRepository:

    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def deposit_add(self, deposit: BankDeposit):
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

    def get_list_corporate_payments(self):
        try:
            NO_ASOCIADO_cat_status_id = self.session_manager.session.query(CatStatus.cat_status_id).where(CatStatus.name == "SIN APLICAR").first()
            if NO_ASOCIADO_cat_status_id is None:
                return {"error": "NO ASOCIADO status not found"}
            NO_ASOCIADO_cat_status_id = NO_ASOCIADO_cat_status_id[0]

            TOTALMENTE_TRANSFERIDO_cat_status_id = self.session_manager.session.query(CatStatus.cat_status_id).where(CatStatus.name == "TOTALMENTE TRANSFERIDO").first()
            if TOTALMENTE_TRANSFERIDO_cat_status_id is None:
                return {"error": "TOTALMENTE TRANSFERIDO status not found"}
            TOTALMENTE_TRANSFERIDO_cat_status_id = TOTALMENTE_TRANSFERIDO_cat_status_id[0]

            PAGOS_COPAN_cat_object_id = self.session_manager.session.query(CatObjects.cat_object_id).where(CatObjects.name == "PAGOS COPAN").first()
            if PAGOS_COPAN_cat_object_id is None:
                return {"error": "PAGOS COPAN object not found"}
            PAGOS_COPAN_cat_object_id = PAGOS_COPAN_cat_object_id[0]

            free_payment_object_status_id = self.session_manager.session.query(ObjectStatus.object_status_id).filter(
                ObjectStatus.cat_object_id == PAGOS_COPAN_cat_object_id,
                ObjectStatus.cat_status_id == NO_ASOCIADO_cat_status_id
            ).first()
            if free_payment_object_status_id is None:
                return {"error": "Free payment object not found"}
            free_payment_object_status_id = free_payment_object_status_id[0]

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
            )
            allPayments = self.session_manager.session.exec(query).all()
            newPayments = []
            for payment in allPayments:
                if(payment[16] == free_payment_object_status_id):
                    newPayments.append(payment)
            return newPayments
        except Exception as e:
            print(f"\nError at get_list_corporate_items: {str(e)}\n")
            return {"error": str(e)}

    def get_all_payments(self):
        try:
            DEPURADO_cat_status_id = self.session_manager.session.query(CatStatus.cat_status_id).where(CatStatus.name == "DEPURADO").first()
            if DEPURADO_cat_status_id is None:
                return {"error": "DEPURADO cat_status_id not found"}
            DEPURADO_cat_status_id = DEPURADO_cat_status_id[0]

            NO_ASOCIADO_cat_status_id = self.session_manager.session.query(CatStatus.cat_status_id).where(CatStatus.name == "NO ASOCIADO").first()
            if NO_ASOCIADO_cat_status_id is None:
                return {"error": "NO ASOCIADO cat_status_id not found"}
            NO_ASOCIADO_cat_status_id = NO_ASOCIADO_cat_status_id[0]

            TOTALMENTE_TRANSFERIDO_cat_status_id = self.session_manager.session.query(CatStatus.cat_status_id).where(CatStatus.name == "TOTALMENTE TRANSFERIDO").first()
            if TOTALMENTE_TRANSFERIDO_cat_status_id is None:
                return {"error": "TOTALMENTE TRANSFERIDO cat_status_id not found"}
            TOTALMENTE_TRANSFERIDO_cat_status_id = TOTALMENTE_TRANSFERIDO_cat_status_id[0]

            PARCIALMENTE_TRANSFERIDO_cat_status_id = self.session_manager.session.query(CatStatus.cat_status_id).where(CatStatus.name == "PARCIALMENTE TRANSFERIDO").first()
            if PARCIALMENTE_TRANSFERIDO_cat_status_id is None:
                return {"error": "PARCIALMENTE TRANSFERIDO cat_status_id not found"}
            PARCIALMENTE_TRANSFERIDO_cat_status_id = PARCIALMENTE_TRANSFERIDO_cat_status_id[0]

            SIN_APLICAR_cat_status_id = self.session_manager.session.query(CatStatus.cat_status_id).where(CatStatus.name == "SIN APLICAR").first()
            if SIN_APLICAR_cat_status_id is None:
                return {"error": "SIN APLICAR cat_status_id not found"}
            SIN_APLICAR_cat_status_id = SIN_APLICAR_cat_status_id[0] 

            PAGOS_COPAN_cat_object_id = self.session_manager.session.query(CatObjects.cat_object_id).where(CatObjects.name == "PAGOS COPAN").first()
            if PAGOS_COPAN_cat_object_id is None:
                return {"error": "PAGOS COPAN cat_object_id not found"}
            PAGOS_COPAN_cat_object_id = PAGOS_COPAN_cat_object_id[0] 

            DEPURADO_object_status_id = self.session_manager.session.query(ObjectStatus.object_status_id).filter(
                ObjectStatus.cat_object_id == PAGOS_COPAN_cat_object_id,
                ObjectStatus.cat_status_id == DEPURADO_cat_status_id
            ).first()
            if DEPURADO_object_status_id is None:
                return {"error": "DEPURADO object_status_id not found"}
            DEPURADO_object_status_id = DEPURADO_object_status_id[0] 

            NO_ASOCIADO_object_status_id = self.session_manager.session.query(ObjectStatus.object_status_id).filter(
                ObjectStatus.cat_object_id == PAGOS_COPAN_cat_object_id,
                ObjectStatus.cat_status_id == NO_ASOCIADO_cat_status_id
            ).first()
            if NO_ASOCIADO_object_status_id is None:
                return {"error": "NO ASOCIADO object_status_id not found"}
            NO_ASOCIADO_object_status_id = NO_ASOCIADO_object_status_id[0] 

            TOTALMENTE_TRANSFERIDO_object_status_id = self.session_manager.session.query(ObjectStatus.object_status_id).filter(
                ObjectStatus.cat_object_id == PAGOS_COPAN_cat_object_id,
                ObjectStatus.cat_status_id == TOTALMENTE_TRANSFERIDO_cat_status_id
            ).first()
            if TOTALMENTE_TRANSFERIDO_object_status_id is None:
                return {"error": "TOTALMENTE TRANSFERIDO object_status_id not found"}
            TOTALMENTE_TRANSFERIDO_object_status_id = TOTALMENTE_TRANSFERIDO_object_status_id[0]

            PARCIALMENTE_TRANSFERIDO_object_status_id = self.session_manager.session.query(ObjectStatus.object_status_id).filter(
                ObjectStatus.cat_object_id == PAGOS_COPAN_cat_object_id,
                ObjectStatus.cat_status_id == PARCIALMENTE_TRANSFERIDO_cat_status_id
            ).first()
            if PARCIALMENTE_TRANSFERIDO_object_status_id is None:
                return {"error": "PARCIALMENTE TRANSFERIDO object_status_id not found"}
            PARCIALMENTE_TRANSFERIDO_object_status_id = PARCIALMENTE_TRANSFERIDO_object_status_id[0]

            SIN_APLICAR_object_status_id = self.session_manager.session.query(ObjectStatus.object_status_id).filter(
                ObjectStatus.cat_object_id == PAGOS_COPAN_cat_object_id,
                ObjectStatus.cat_status_id == SIN_APLICAR_cat_status_id
            ).first()
            if SIN_APLICAR_object_status_id is None:
                return {"error": "SIN APLICAR object_status_id not found"}
            SIN_APLICAR_object_status_id = SIN_APLICAR_object_status_id[0] 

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
            print(f"Error: {str(e)}")
            return {"error": str(e)}



    def get_list_subsidiaries_names(self) -> List[str]:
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
            print(f"\nError at get_list_subsidiaries_names: {str(e)}\n")
            return {"error": str(e)}
    
    def update_payments(self, payments_to_update):
        try:
            NO_ASOCIADO_cat_status_id = self.session_manager.session.query(CatStatus.cat_status_id).where(CatStatus.name == "NO ASOCIADO").first()
            if NO_ASOCIADO_cat_status_id is None:
                return {"error": "NO ASOCIADO status not found"}
            NO_ASOCIADO_cat_status_id = NO_ASOCIADO_cat_status_id[0]

            TOTALMENTE_TRANSFERIDO_cat_status_id = self.session_manager.session.query(CatStatus.cat_status_id).where(CatStatus.name == "TOTALMENTE TRANSFERIDO").first()
            if TOTALMENTE_TRANSFERIDO_cat_status_id is None:
                return {"error": "TOTALMENTE TRANSFERIDO status not found"}
            TOTALMENTE_TRANSFERIDO_cat_status_id = TOTALMENTE_TRANSFERIDO_cat_status_id[0]

            PAGOS_COPAN_cat_object_id = self.session_manager.session.query(CatObjects.cat_object_id).where(CatObjects.name == "PAGOS COPAN").first()
            if PAGOS_COPAN_cat_object_id is None:
                return {"error": "PAGOS COPAN object not found"}
            PAGOS_COPAN_cat_object_id = PAGOS_COPAN_cat_object_id[0]

            origin_payment_object_status_id = self.session_manager.session.query(ObjectStatus.object_status_id).filter(
                ObjectStatus.cat_object_id == PAGOS_COPAN_cat_object_id,
                ObjectStatus.cat_status_id == TOTALMENTE_TRANSFERIDO_cat_status_id  
            ).first()
            if origin_payment_object_status_id is None:
                return {"error": "Origin payment object status not found"}
            origin_payment_object_status_id = origin_payment_object_status_id[0]

            new_payment_object_status_id = self.session_manager.session.query(ObjectStatus.object_status_id).filter(
                ObjectStatus.cat_object_id == PAGOS_COPAN_cat_object_id,
                ObjectStatus.cat_status_id == NO_ASOCIADO_cat_status_id
            ).first()
            if new_payment_object_status_id is None:
                return {"error": "New payment object status not found"}
            new_payment_object_status_id = new_payment_object_status_id[0]

            for payment in payments_to_update:
                payment_id = payment["id"]
                if payment_id:
                    foundPayment = self.session_manager.session.query(BankDeposit).filter(BankDeposit.bank_deposit_id == payment_id).one_or_none()
                    if(foundPayment):
                        # setattr(foundPayment, "subsidiary_id", payment["sucursal_destino"])
                        setattr(foundPayment, "updated_at", pendulum.now(TZ))
                        setattr(foundPayment, "object_status_id", origin_payment_object_status_id)
                        self.session_manager.session.add(foundPayment)

                        new_payment_company_id = self.session_manager.session.query(SubsidiaryCompanies.company_id).filter(SubsidiaryCompanies.subsidiary_id == payment["sucursal_destino"]).first()
                        if new_payment_company_id is None:
                            return {"error": f"Company ID for subsidiary {payment['sucursal_destino']} not found"}
                        new_payment_company_id = new_payment_company_id[0]

                        new_payment = BankDeposit(
                            bank_deposit_id = uuid7(),
                            bank_account = payment["bank_account"],
                            bank_deposit_date = payment["bank_deposit_date"],
                            bank_link = payment["bank_link"],
                            cat_banking_institution_id = payment["cat_banking_institution_id"],
                            cat_banking_institution_name = payment["cat_banking_institution_name"],
                            cat_formapago_sat_id = payment["cat_formapago_sat_id"],
                            cat_moneda_sat_id = payment["cat_moneda_sat_id"],
                            cat_moneda_sat_name = payment["cat_moneda_sat_name"],
                            company_id = new_payment_company_id,
                            concept = payment["concept"],
                            customer_id = payment["customer_id"],
                            customers_reference_key = payment["customers_reference_key"],
                            exchange_type = payment["exchange_type"],
                            object_status_id = new_payment_object_status_id,
                            reference_bankfeed = payment["reference_bankfeed"],
                            serial_number = payment["serial_number"],
                            subsidiary_id = payment["sucursal_destino"],
                            sucursal = payment["sucursal"],
                            total_amount = payment["total_amount"],
                            created_at = pendulum.now(TZ),
                            company_id_origin = foundPayment.company_id,
                            subsidiary_id_origin = foundPayment.subsidiary_id,
                            bank_deposit_id_origin = foundPayment.bank_deposit_id,
                        )
                        self.session_manager.session.add(new_payment)

                        self.session_manager.session.commit()
                    else:
                        return {"error": f"Paymment with {payment_id} not found"}
                else:
                    return {"error": "Payment Id not provided"}
            return random.randint(1, 1000)
        except Exception as e:
            print(f"\nError at update_payments: {str(e)}\n")
            return {"error": str(e)}

    def split_payment(self, payments):
        try:
            with self.session_manager.session.begin():
                NO_ASOCIADO_cat_status_id = self.session_manager.session.query(CatStatus.cat_status_id).where(CatStatus.name == "NO ASOCIADO").first()
                if NO_ASOCIADO_cat_status_id is None:
                    return {"error": "NO ASOCIADO status not found"}
                NO_ASOCIADO_cat_status_id = NO_ASOCIADO_cat_status_id[0]

                TOTALMENTE_TRANSFERIDO_cat_status_id = self.session_manager.session.query(CatStatus.cat_status_id).where(CatStatus.name == "TOTALMENTE TRANSFERIDO").first()
                if TOTALMENTE_TRANSFERIDO_cat_status_id is None:
                    return {"error": "TOTALMENTE TRANSFERIDO status not found"}
                TOTALMENTE_TRANSFERIDO_cat_status_id = TOTALMENTE_TRANSFERIDO_cat_status_id[0]

                PAGOS_COPAN_cat_object_id = self.session_manager.session.query(CatObjects.cat_object_id).where(CatObjects.name == "PAGOS COPAN").first()
                if PAGOS_COPAN_cat_object_id is None:
                    return {"error": "PAGOS COPAN object not found"}
                PAGOS_COPAN_cat_object_id = PAGOS_COPAN_cat_object_id[0]

                origin_payment_object_status_id = self.session_manager.session.query(ObjectStatus.object_status_id).filter(
                    ObjectStatus.cat_object_id == PAGOS_COPAN_cat_object_id,
                    ObjectStatus.cat_status_id == TOTALMENTE_TRANSFERIDO_cat_status_id  
                ).first()
                if origin_payment_object_status_id is None:
                    return {"error": "Origin payment object status not found"}
                origin_payment_object_status_id = origin_payment_object_status_id[0]

                new_payment_object_status_id = self.session_manager.session.query(ObjectStatus.object_status_id).filter(
                    ObjectStatus.cat_object_id == PAGOS_COPAN_cat_object_id,
                    ObjectStatus.cat_status_id == NO_ASOCIADO_cat_status_id
                ).first()
                if new_payment_object_status_id is None:
                    return {"error": "New payment object status not found"}
                new_payment_object_status_id = new_payment_object_status_id[0]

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
                        bank_deposit_id = uuid7(),
                        bank_account = origin_payment["bank_account"],
                        bank_deposit_date = origin_payment["bank_deposit_date"],
                        bank_link = origin_payment["bank_link"],
                        cat_banking_institution_id = origin_payment["cat_banking_institution_id"],
                        cat_banking_institution_name = origin_payment["cat_banking_institution_name"],
                        cat_formapago_sat_id = origin_payment["cat_formapago_sat_id"],
                        cat_moneda_sat_id = origin_payment["cat_moneda_sat_id"],
                        cat_moneda_sat_name = origin_payment["cat_moneda_sat_name"],
                        company_id = origin_payment["company_id"],
                        concept = origin_payment["concept"],
                        customer_id = origin_payment["customer_id"],
                        customers_reference_key = origin_payment["customers_reference_key"],
                        exchange_type = origin_payment["exchange_type"],
                        object_status_id = new_payment_object_status_id,
                        reference_bankfeed = origin_payment["reference_bankfeed"],
                        serial_number = origin_payment["serial_number"],
                        subsidiary_id = origin_payment["subsidiary_id"],
                        sucursal = origin_payment["sucursal"],
                        created_at = pendulum.now(TZ),
                        total_amount = origin_total_amount,
                        company_id_origin = original_origin_payment.company_id,
                        subsidiary_id_origin = original_origin_payment.subsidiary_id,
                        bank_deposit_id_origin = original_origin_payment.bank_deposit_id,
                    )
                    self.session_manager.session.add(new_origin_payment)

                for payment in new_payments:
                    new_payment_company_id = self.session_manager.session.query(SubsidiaryCompanies.company_id).filter(
                        SubsidiaryCompanies.subsidiary_id == payment["subsidiary_id"]
                    ).first()
                    if new_payment_company_id is None:
                        return {"error": f"Company ID not found for subsidiary_id {payment['subsidiary_id']}"}
                    new_payment_company_id = new_payment_company_id[0]

                    new_payment = BankDeposit(
                        bank_deposit_id = uuid7(),
                        bank_account = payment["bank_account"],
                        bank_deposit_date = payment["bank_deposit_date"],
                        bank_link = payment["bank_link"],
                        cat_banking_institution_id = payment["cat_banking_institution_id"],
                        cat_banking_institution_name = payment["cat_banking_institution_name"],
                        cat_formapago_sat_id = payment["cat_formapago_sat_id"],
                        cat_moneda_sat_id = payment["cat_moneda_sat_id"],
                        cat_moneda_sat_name = payment["cat_moneda_sat_name"],
                        company_id = new_payment_company_id,
                        concept = payment["concept"],
                        customer_id = payment["customer_id"],
                        customers_reference_key = payment["customers_reference_key"],
                        exchange_type = payment["exchange_type"],
                        object_status_id = new_payment_object_status_id,
                        reference_bankfeed = payment["reference_bankfeed"],
                        serial_number = payment["serial_number"],
                        subsidiary_id = payment["subsidiary_id"],
                        sucursal = payment["sucursal"],
                        total_amount = payment["total_amount"],
                        created_at = pendulum.now(TZ),
                        company_id_origin = original_origin_payment.company_id,
                        subsidiary_id_origin = original_origin_payment.subsidiary_id,
                        bank_deposit_id_origin = original_origin_payment.bank_deposit_id,
                    )
                    self.session_manager.session.add(new_payment)

            return random.randint(1, 1000)

        except Exception as e:
            print(f"\nError at split_payment: {str(e)}\n")
            return {"error": str(e)}

    def get_associated_payments(self, id):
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
            print(f"\nError at get_associated_payments: {str(e)}\n")
            return {"error": str(e)}

    def edit_payment(self, payments):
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
            print(f"\nError at edit_payment: {str(e)}\n")
            return {"error": str(e)}

    def debug_payment(self, payment_id):
        try:
            # return random.randint(1, 1000)
            with self.session_manager.session.begin():
                DEPURADO_cat_status_id = self.session_manager.session.query(CatStatus.cat_status_id).where(CatStatus.name == "DEPURADO").first()
                if DEPURADO_cat_status_id is None:
                    return {"error": "DEPURADO cat_status_id not found"}
                DEPURADO_cat_status_id = DEPURADO_cat_status_id[0]

                PAGOS_COPAN_cat_object_id = self.session_manager.session.query(CatObjects.cat_object_id).where(CatObjects.name == "PAGOS COPAN").first()
                if PAGOS_COPAN_cat_object_id is None:
                    return {"error": "PAGOS COPAN object not found"}
                PAGOS_COPAN_cat_object_id = PAGOS_COPAN_cat_object_id[0]

                debugged_payment_object_status_id = self.session_manager.session.query(ObjectStatus.object_status_id).filter(
                    ObjectStatus.cat_object_id == PAGOS_COPAN_cat_object_id,
                    ObjectStatus.cat_status_id == DEPURADO_cat_status_id
                ).first()
                if debugged_payment_object_status_id is None:
                    return {"error": "Origin payment object status not found"}
                debugged_payment_object_status_id = debugged_payment_object_status_id[0]

                if payment_id is None:
                    return {"error": "The payment id is missing"}

                found_payment = self.session_manager.session.query(BankDeposit).filter(
                    BankDeposit.bank_deposit_id == payment_id
                ).first()

                if found_payment is None:
                    return {"error": f"BankDeposit not found with id: {payment_id}"}

                found_payment.object_status_id = debugged_payment_object_status_id
                found_payment.updated_at = pendulum.now(TZ)
                self.session_manager.session.add(found_payment)

            return random.randint(1, 1000)

        except Exception as e:
            print(f"\nError at split_payment: {str(e)}\n")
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
        self.session.session.add(payment)

    def link_customer(self, _filterupdate: dict):

        query = select(Payment).where(Payment.payment_id == _filterupdate["payment_id"])
        payment = self.session.session.exec(query).one()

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

        self.session.session.add(payment)
        self.session.session.commit()

    def bulk_insert_partials(self, data):
        self.session.bulk_insert_mappings(Payment, data)

    def update_payment(self, payment_data):
        payment_id = payment_data.get("payment_id")
        if payment_id:
            query = select(Payment).where(Payment.payment_id == payment_id)
            payment = self.session.exec(query).one_or_none()

            if payment:
                for field, value in payment_data.items():
                    setattr(payment, field, value)
                payment.updated_at = pendulum.now(TZ)
                self.session.add(payment)
                self.session.commit()
            else:
                raise Exception(f"Warning: Payment with ID {payment_id} not found.")
        else:
            raise Exception("Warning: Payment ID not provided in payment data.")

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
        return self.session.session.exec(query).one_or_none()

    def get_validate_bank_deposit(self, payment_id):
        query = select(Payment.bank_deposit_id).where(Payment.payment_id == payment_id)
        return self.session.session.exec(query).one_or_none()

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
                CatStatus.name,
                CatMonedaSat.c_moneda.label("currency_symbol"),
                CatMonedaSat.short_name.label("currency_name"),
                CatMonedaSat.name.label("type_currency"),
                CatMonedaSat.cat_moneda_sat_id.label("currency_id"),
                CatTaxes.short_name.label("tax_short_name"),
                CatTaxes.cat_tax_id.label("tax_id"),
                CatStatus.name.label("payment_status"),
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
