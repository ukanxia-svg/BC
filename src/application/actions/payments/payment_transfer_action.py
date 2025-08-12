import json
import logging
import traceback
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pendulum
from result import Err, Ok
from uuid_extensions import uuid7

from application.actions.custom_action import register_action
from application.actions.notifications.notificactions import (
    get_notification_portal_payments_invoices, get_struct_config_notification,
    send_notification)
from application.actions.promissory_note.promissory_note_action import \
    invoice_promissory_note_notification
from application.events_manager import DOMAIN_EVENTS
from domain.entities.catalogs import cat_payment_invoice
from domain.entities.catalogs.cat_banking_institutions import \
    CatBankingInstitution
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.filter import FilterBilling, UpdateCustomer
from domain.entities.invoice.invoices import Invoices
from domain.entities.payments.bank_deposit import BankDeposit
from domain.entities.payments.payments import Payment
from domain.entities.promissory_note.invoice_promissory_note import \
    InvoicePromissoryNote
from domain.entities.promissory_note.promissory_notes import \
    PromissoryNote as ePromissoryNote
from domain.repositories.base_repository import BaseRepository
from domain.repositories.catalogs.cat_concept_payment_repository import \
    ConceptPaymentRepository
from domain.repositories.catalogs.cat_formapago_sat_repository import \
    CatFormaPagoRepository
from domain.repositories.catalogs.cat_tax_repository import \
    CatTaxesRepository as CatalogCatTaxesRepository
from domain.repositories.Contract.contract import ContractRepository
from domain.repositories.customer.customer_integration import \
    CustomerIntegrationRepository
from domain.repositories.customer.customers import CustomerRepository
from domain.repositories.invoice.invoice_repository import (
    InvoiceBalanceRepository, InvoiceRepository)
from domain.repositories.payments.payments import (
    BankDepositRepository, CatBankingInstitutionRepository, CatTaxesRepository,
    IdentifiedPaymentsRepository, PaymentRepository,
    RelationshipPaymentInvoiceRepository)
from domain.repositories.promissory_note.promissorynotes_repository import (
    InvoicePromissoryNoteRepository, PromissoryNoteRepository)
from domain.utils.constants import (NOTIFICATION_PROMISSORY, SOCIETY_DEFAULT,
                                    TZ, CatConversionType, CatDocumentTypes,
                                    DecimalsLimits, ErrorCode, Subsidiaries)
from domain.utils.data_sanitization_utils import (deep_type_to_string,
                                                  float_to_amount_string)
from domain.utils.replace_to_str import replace_to_str
from domain.utils.response_message import ErrorMessage, OkMessage
from domain.utils.responses import Pagination, ResponseInvoice, ResponsePayment
from domain.utils.rounder import round_up_totals
from domain.utils.serialization import make_serializable
from domain.utils.status_enums import (Facturas, FormaPago, Pagos, PagosCopan,
                                       PromissoryNote, Taxes)
from domain.utils.validations_requests import (
    is_within_amount_range, parse_request_create_payment_invoice,
    parse_request_payment_invoice_list)
from infrastructure.session_manager import SessionManager
from infrastructure.session_transaction import session_transaction
from domain.utils.validatium.src.handle_flag import handle_flag
from domain.utils.constants import Features
from application.actions.payment_supplement.payment_supplement_action import create_payment_supplement

logger = logging.getLogger(__name__)

