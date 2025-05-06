from dataclasses import fields
from decimal import Decimal
from application.Mappers.DetailsMapper import map_to_detail
from application.Mappers.FixedDataMapper import map_to_fixed_data_xml
from application.Mappers.GeneralPublicMapper import map_to_general_public_xml
from application.Mappers.HeaderMapper import map_to_header_xml
from application.factories.TaxPipelineFactory import build_pipeline
from domain.aggregates.InvoiceAggregate import InvoiceAggregate
from domain.entities2.Invoices.GeneralPublicEntity import GeneralPublic
from domain.entities2.Invoices.InvoiceClassificationEntity import InvoiceClassification
from domain.entities2.Invoices.InvoiceEntity import Invoices
from domain.entities2.Invoices.InvoiceFixedDataEntity import InvoiceFixData
from domain.entities2.Invoices.XmlEntity import XmlEntity
from domain.utils.business_constants import Business_constants
from domain.utils.constants import CatDocumentTypes



class InvoiceBuilder:
    def __init__(self, data: dict):
        self.email = data.get("email", "")
        data["created_by"] = data.get("email", "developer@kodevox.com")
        self.invoice_id = data.get("invoice_id", None)
        self.iva_tax_number = data.get("iva_tax_number", "0.16")
        
        self.aggregate = InvoiceAggregate(
            invoice=Invoices.from_dict(data),
            fixed_data=None,
            classification=None,
            details=[],
            data=data,
        )

    def with_fixed_data(self):
        payload = self.aggregate.data.get("invoice_fixed_data")
        self.aggregate.fixed_data = InvoiceFixData(**payload)
        self.aggregate.invoice.customer_id = payload["customer_id"]
        return self

    def with_details(self):
        detail_payloads = self.aggregate.data.get("invoice_details", [])

        for item in detail_payloads:
            item.update({
                "invoice_id": self.invoice_id,
                "iva_tax_number": self.iva_tax_number,
			})
            detail = map_to_detail(item)
            tax_strategy = build_pipeline(subsidiary_id=self.aggregate.data.get("subsidiary_id"))
            tax_strategy.execute(context=detail)
            self.aggregate.details.append(detail)
            
        self.aggregate.calculate_invoice_total()
        self.aggregate.calculate_invoice_subtotal()
        self.aggregate.calculate_invoice_iva()
        return self

    def with_classification(self):
        payload = self.aggregate.data.get("invoice_classification")
        self.aggregate.classification = InvoiceClassification(**payload)
        # self.aggregate.invoice.classification_id = payload["invoice_classification_id"]
        return self
    
    def with_general_public(self):
        payload = self.aggregate.data.get("general_public")
        if payload and self.aggregate.fixed_data.rfc == Business_constants.RFC_GENERAL_PUBLIC:
            self.aggregate.general_public = GeneralPublic(
                **payload, document_id=self.aggregate.invoice.invoice_id, cat_document_type_id=CatDocumentTypes.FACTURA.value, created_by=self.email
                )
            
        return self
    
    #def with_cuenta_tercero(self):
    #    payload = self.aggregate.data.get("invoice_cuenta_terceros")
    #    if payload:
	#		self.aggregate.cuenta_tercero = InvoiceClassification(**payload)
	#		# self.aggregate.invoice.classification_id = payload["invoice_classification_id"]
        
    #    return self
		
    
    def with_addendas(self):
        payload = self.aggregate.data.get("invoice_addendas")
        # Addenda logic can be implemented here
        return self

    def with_xml(self):
        #contruccion de fixData
        fixed_data = map_to_fixed_data_xml(self.aggregate.fixed_data)
        
		#contruccion de header
        header = map_to_header_xml(self.aggregate)
        
		#contruccion de GeneralPublic
        general_public = None
        if self.aggregate.general_public:
             general_public = map_to_general_public_xml(self.aggregate.data.get("general_public", {}))
        
		# complementar el header
        header.data_general_data = general_public
        header.fixed_data = fixed_data
        xml = XmlEntity(header=header)
        return self

    def build(self) -> InvoiceAggregate:
        return self.aggregate
