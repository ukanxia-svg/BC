import uuid
from sqlmodel import Field,Boolean
from typing import List,Optional
from pydantic import BaseModel




class RequestRPaymentInvoice(BaseModel):
     created_by:str
     currency_id:str
     customer_id:str
     company_id:str
     subsidiary_id:str 
     exist_exchange_rate:bool
     conversion_type_id:Optional[str] = Field(default=None)
     reference_bankfeed:str
     invoices_list:Optional[List["RelateInvoiceData"]]
     payments_list:Optional[List["RelatePaymentData"]]
     payment_invoice_relation_date:str


class RelatePaymentData(BaseModel):
     payment_id:str
     payment_date:str 
     amount_relate_payment:str 
     tax_id:str 


class RelateInvoiceData(BaseModel):
     invoice_id:str 
     amount_relate_invoice:str
     exchange_rate:Optional[str]=Field(default=None)
     tax_id:str 
