from decimal import Decimal
from pydantic import BaseModel, Field
import uuid
from typing import List, Optional, Union, Literal
import datetime
from domain.entities.catalogs.cat_object import CatObjects
from domain.entities.catalogs.cat_status import CatStatus
from domain.entities.base_entity import ModelBase
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.companies.company import CompanyNames, CompanyNamesRegimen



class FilterBilling(BaseModel):
    page: Optional[int] = Field(default=None)
    max_rows: Optional[int] = Field(default=None)
    field_order: Optional[str] = Field(default=None)
    payment_id: Optional[uuid.UUID] = Field(default=None)
    customer_id: Optional[uuid.UUID] = Field(default=None)
    customer_ids: Optional[str] = Field(default=None)
    company_id: Optional[uuid.UUID] = Field(default=None)
    cie_sap: Optional[str] = Field(default=None)
    subsidiary_id: Optional[uuid.UUID] = Field(default=None)
    date_init: Optional[str] = Field(default=None)
    date_end: Optional[str] = Field(default=None)
    reference_bankfeed: Optional[str] = Field(default=None)
    short_name: Optional[str] = Field(default=None)
    long_name: Optional[str] = Field(default=None)
    name: Optional[str] = Field(default=None)
    rfc: Optional[str] = Field(default=None)
    zip_code: Optional[str] = Field(default=None)
    street: Optional[str] = Field(default=None)
    country: Optional[str] = Field(default=None)
    sap_reference: Optional[str] = Field(default=None)
    cat_status_id: Optional[str] = Field(default=None)
    action_type: Optional[str] = Field(default=None)
    regimenfiscal_sat: Optional[str] = Field(default=None)
    street: Optional[str] = Field(default=None)
    outdoor_number: Optional[str] = Field(default=None)
    indoor_number: Optional[str] = Field(default=None)
    neighborhood: Optional[str] = Field(default=None)
    search_customer: Optional[str] = Field(default=None)
    invoice_id: Optional[str] = Field(default=None)
    folio_interface_init: Optional[str] = Field(default=None)
    folio_interface_end: Optional[str] = Field(default=None)
    folio_invoice_init: Optional[str] = Field(default=None)
    folio_invoice_end: Optional[str] = Field(default=None)
    amount_init: Optional[float] = Field(default=None)
    amount_end: Optional[float] = Field(default=None)
    status: Optional[str] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    contract_id: Optional[uuid.UUID] = Field(default=None)
    cat_type_tax_id: Optional[uuid.UUID] = Field(default=None)
    object_status_ids: Optional[list] = Field(default=None)
    customer_name_id: Optional[uuid.UUID] = Field(default=None)
    customers_ids: Optional[list] = Field(default=[])
    company_ids: Optional[list] = Field(default=[])
    coin_ids: Optional[list] = Field(default=[])
    uuid_postmark: Optional[uuid.UUID] = Field(default=None)
    cat_invoices_types_ids: Optional[list] = Field(default=[])
    customer_integration_ids: Optional[list] = Field(default=[])
    customer_integration_id: Optional[uuid.UUID] = Field(default=None)
    tax_number: Optional[str] = Field(default=None)
    contract_invoice_short: Optional[str] = Field(default=None)
    payment_invoice_ids: Optional[list] = Field(default=None)
    payments_ids: Optional[list] = Field(default=None)
    process_type: Optional[str] = Field(default=None)
    invoices_formatted_folio: Optional[list] = Field(default=None)
    search_account: Optional[str] = Field(default=None)
    subsidiary_ids: Optional[list] = Field(default=None)
    invoice_ids: Optional[list] = Field(default=[])

class FilterBillingCreditNotes(BaseModel):
    subsidiary_id: Optional[uuid.UUID] = Field(default=None)
    date_init: Optional[str] = Field(default=None)
    date_end: Optional[str] = Field(default=None)
    page: Optional[int] = Field(default=0)
    page_size: Optional[int] = Field(default=0)
    customer_id: Optional[uuid.UUID] = Field(default=None)
    company_id: Optional[uuid.UUID] = Field(default=None)
    customer_integration_id: Optional[uuid.UUID] = Field(default=None)
class UpdateCustomer(BaseModel):
    associate: Optional[bool] = Field(default=0)
    payment_id: Optional[uuid.UUID] = Field(default=None)
    customer_id: Optional[uuid.UUID] = Field(default=None)
    cat_tax_id: Optional[uuid.UUID] = Field(default=None)
    customer_name_id: Optional[uuid.UUID] = Field(default=None)
    financial_expense: Optional[int] = Field(default=0)
    short_name: Optional[str] = Field(default=None)
    name: Optional[str] = Field(default=None)
    rfc: Optional[str] = Field(default=None)
    zip_code: Optional[str] = Field(default=None)
    sap_reference: Optional[str] = Field(default=None)
    customer_name_integration_id: Optional[uuid.UUID] = Field(default=None)


class FilterCreditNotes(BaseModel):
    credit_note_id: Optional[uuid.UUID] = Field(default=None)
    company_id: Optional[str] = Field(default=None)
    serial: Optional[str] = Field(default=None)
    credit_note_folio_start: Optional[str] = Field(default=None)
    credit_note_folio_end: Optional[str] = Field(default=None)
    date_init: Optional[str] = Field(default=None)
    date_end: Optional[str] = Field(default=None)
    client_names: Optional[str] = Field(default=None)
    client_short_names: Optional[str] = Field(default=None)
    customer_ids: Optional[str] = Field(default=None)
    status: Optional[str] = Field(default=None)
    subtotal_start: Optional[float] = Field(default=None)
    subtotal_end: Optional[float] = Field(default=None)
    tax: Optional[uuid.UUID] = Field(default=None)
    total: Optional[float] = Field(default=None)
    currency: Optional[str] = Field(default=None)
    cancellation_request_id: Optional[uuid.UUID] = Field(default=None)
    cancellation_request_status: Optional[str] = Field(default=None)
    cancellation_request_date: Optional[datetime.datetime] = Field(default=None)
    uuid_postmark: Optional[uuid.UUID] = Field(default=None)
    subsidiary_id: uuid.UUID
    page: Optional[int] = Field(default=0)
    page_size: Optional[int] = Field(default=0)
    customer_integration_ids: Optional[str] = Field(default=None)


class FilterInvoiceForCFDIRelationship(BaseModel):
    customer_id: Optional[uuid.UUID] = Field(default=None)
    subsidiary_id: Optional[uuid.UUID] = Field(default=None)
    company_id: Optional[uuid.UUID] = Field(default=None)
    contract_id: Optional[uuid.UUID] = Field(default=None) 
    date_invoice_init: Optional[datetime.datetime] = Field(default=None)
    date_invoice_end: Optional[datetime.datetime] = Field(default=None)
    offset: Optional[int] = Field(default=0)
    limit: Optional[int] = Field(default=0)


class FilterCompaniSubsidiaryProducts(BaseModel):
    company_id: Optional[uuid.UUID] = Field(default=None)
    subsidiary_id: Optional[uuid.UUID] = Field(default=None)
    search_companies: Optional[str] = Field(default=None)


class FilterPaymentInvoice(BaseModel):
    page: Optional[int] = Field(default=0)
    per_page: Optional[int] = Field(default=0)
    offset: Optional[int] = Field(default=0)
    limit: Optional[int] = Field(default=0)
    customer_id: Optional[str] = Field(default=None)
    company_id: Optional[str] = Field(default=None)
    date_init: Optional[str] = Field(default=None)
    date_end: Optional[str] = Field(default=None)
    customer_integration_id: Optional[uuid.UUID] = Field(default=None)
    society: Optional[str] = Field(default=None)

    def __init__(self, **kwargs):
        BaseModel.__init__(self, **kwargs)
        self.segment_calculator()

    def segment_calculator(self):
        self.offset = (self.page - 1) * self.per_page
        self.limit = self.per_page


class FilterStatusByObject(BaseModel):
    cat_object_id: uuid.UUID
class FilterPolicyByClassification(BaseModel):
    cat_invoice_type_id: Optional[uuid.UUID] = Field(default=None)
    cat_invoice_subcategory_id: Optional[uuid.UUID] = Field(default=None)
    cat_invoice_operation_class_id: Optional[uuid.UUID] = Field(default=None)
    cat_payment_invoice_id: Optional[uuid.UUID] = Field(default=None)


class FilterPromissoryNote(BaseModel):
    customer_id: Optional[uuid.UUID] = Field(default=None)
    company_id: Optional[uuid.UUID] = Field(default=None)
    year: Optional[int] = Field(default=None)
    contract_id: Optional[uuid.UUID] = Field(default=None)
    date_init: Optional[str] = Field(default=None)
    date_end: Optional[str] = Field(default=None)


class FilterSubjects(BaseModel):
    document_type_id: Optional[uuid.UUID] = Field(default=None)
    subsidiary_id: Optional[uuid.UUID] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    cat_document_type_id: Optional[uuid.UUID] = Field(default=None)


class FilterContract(BaseModel):
    contract_id: Optional[uuid.UUID] = Field(default=None)
    contract_year: Optional[str] = Field(default=None)
    customer_id: Optional[uuid.UUID] = Field(default=None)
    company_id: Optional[uuid.UUID] = Field(default=None)
    customer_integration_id: Optional[uuid.UUID] = Field(default=None)
    short_name: Optional[str] = Field(default=None)
    subsidiary_id: Optional[uuid.UUID] = Field(default=None)

class FilterCompanySeries(BaseModel):
    company_id: Optional[uuid.UUID] = Field(default=None)
    subsidiary_id: Optional[uuid.UUID] = Field(default=None)
    is_electronic: Optional[bool]  = Field(default=False)
    cat_document_type_id: Optional[uuid.UUID] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    search_companies: str | None = None


class FilterSeries(BaseModel):
    cat_serie_id: str|None
    is_electronic: bool|None
    company_id: str|None
    object_status_id: str|None
    cat_document_type_id: str|None

class FilterConversionType(BaseModel):
    cat_conversion_type_id: Optional[uuid.UUID] = Field(default=None) 

class FilterPromissoryNote(BaseModel):
    customer_id: Optional[uuid.UUID] = Field(default=None)
    company_id: Optional[uuid.UUID] = Field(default=None)
    year: Optional[int] = Field(default=None)
    contract_id: Optional[uuid.UUID] = Field(default=None)
    date_init: Optional[str] = Field(default=None)
    date_end: Optional[str] = Field(default=None)
    promissory_note_id: Optional[uuid.UUID] = Field(default=None)
    customer_integration_id: Optional[uuid.UUID] = Field(default=None)
    object_status_id: Optional[str] = Field(default=None)
    page: Optional[int] = Field(default=1)
    page_size: Optional[int] = Field(default=25)

class FilterBusinessAreas(BaseModel):
    company_id: Optional[uuid.UUID] = Field(default=None)
    subsidiary_id: Optional[uuid.UUID] = Field(default=None)
    search_text: Optional[str] = Field(default=None)
class FilterPaymentReceipt(BaseModel):
    integration_payment_receipt_id: uuid.UUID = Field(default=None)
    payment_id: uuid.UUID = Field(default=None)
    invoice_id: uuid.UUID = Field(default=None)
    rel_id: uuid.UUID = Field(default=None)
    is_available: str = Field(default=None)

class ObjectStatusFilter(ModelBase):
    cat_object: CatObjects = Field(default=None)
    object_status: List[ObjectStatus] = []

class CompanyNameWithRegimen(ModelBase):
    company_name: CompanyNames = Field(default=None)
    company_name_regimen: List[CompanyNamesRegimen] = []


class FilterInvoicesByCompanyClientYear(BaseModel):
    customer_id: Optional[uuid.UUID] = Field(default=None)
    company_id: Optional[uuid.UUID] = Field(default=None)
    subsidiary_id: Optional[uuid.UUID] = Field(default=None)
    year: Optional[str] = Field(default=None)  
    invoice_id: Optional[uuid.UUID] = Field(default=None)
    customer_integration_id: Optional[uuid.UUID] = Field(default=None)

class FilterContractsByCompanyClientYear(BaseModel):
    customer_id: Optional[uuid.UUID] = Field(default=None)
    company_id: Optional[uuid.UUID] = Field(default=None)
    subsidiary_id: Optional[uuid.UUID] = Field(default=None)
    year: Optional[str] = Field(default=None)  
    contract_id: Union[uuid.UUID, Literal['sin_contrato']] = Field(default=None)
    short_name: Optional[uuid.UUID] = Field(default=None)
    customer_integration_id: Optional [uuid.UUID] = Field(default=None)

class FilterContractsInvoiceByInvoiceId(BaseModel):
    contract_id: Optional[uuid.UUID] = Field(default=None)


class FilterContractsByContractId(BaseModel):
    contract_id: Optional[uuid.UUID] = Field(default=None)

class FilterInvoicesByContractId(BaseModel):
    contract_id: Union[uuid.UUID, Literal['sin_contrato']] = Field(default=None)

class FilterInvoicesBatch(BaseModel):
    subsidiary_id: Optional[uuid.UUID] = Field(default=None)
    cat_type_tax_id: Optional[uuid.UUID] = Field(default=None)
    tax_number: Optional[float] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    cat_invoice_type_id: Optional[uuid.UUID] = Field(default=None)
    cat_invoice_subcategory_id: Optional[uuid.UUID] = Field(default=None)
    short_name: Optional[str] = Field(default=None)
    ri: Optional[str] = Field(default=None)
    cat_series: Optional[str] = Field(default=None)
    rfc: Optional[str] = Field(default=None)
    cp: Optional[str] = Field(default=None)

class FilterInvoiceBuilder(ModelBase):
    subsidiary_id: Optional[uuid.UUID] = Field(default=None)
    cat_type_tax_id: Optional[uuid.UUID] = Field(default=None)
    tax_number: Optional[float] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)
    cat_invoice_type_id: Optional[uuid.UUID] = Field(default=None)
    cat_invoice_subcategory_id: Optional[uuid.UUID] = Field(default=None)
    short_name: Optional[str] = Field(default=None)
    ri: Optional[str] = Field(default=None)
    cat_series: Optional[str] = Field(default=None)
    rfc: Optional[str] = Field(default=None)
    cp: Optional[str] = Field(default=None)

class FilterInvoiceRequest(ModelBase):
    date_init: Optional[str] = Field(default=None)
    date_end: Optional[str] = Field(default=None)
    process_type: Optional[str] = Field(default=None)
    folio_request: Optional[str] = Field(default=None)
    company_ids: Optional[list] = Field(default=None)
    customer_ids: Optional[list] = Field(default=None)
    page: Optional[int] = Field(default=None)
    max_rows: Optional[int] = Field(default=None)

class FilterInvoiceSolicitude(ModelBase):
    invoice_request_id: Optional[uuid.UUID] = Field(default=None)
    object_status_id: Optional[uuid.UUID] = Field(default=None)