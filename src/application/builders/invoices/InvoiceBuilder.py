from dataclasses import fields
from decimal import Decimal
from application.Mappers.DetailsMapper import map_to_detail
from application.Mappers.FixedDataMapper import map_to_fixed_data_xml
from application.Mappers.GeneralPublicMapper import map_to_general_public_xml
from application.Mappers.HeaderMapper import map_to_header_xml
from application.factories.TaxPipelineFactory import build_pipeline
from domain.aggregates.InvoiceAggregate import InvoiceAggregate
from domain.entities2.Invoices.AddendasEntity import RegistersAddendasDetails, RegistersAddendasHeaders
from domain.entities2.Invoices.CFDIRelationshipEntity import CfdisRelationship
from domain.entities2.Invoices.ContractInvoiceEntity import ContractInvoice
from domain.entities2.Invoices.FlightPlanEntity import FlightPlan
from domain.entities2.Invoices.GeneralPublicEntity import GeneralPublic
from domain.entities2.Invoices.InvoiceClassificationEntity import InvoiceClassification
from domain.entities2.Invoices.InvoiceEntity import Invoices
from domain.entities2.Invoices.InvoiceFixedDataEntity import InvoiceFixData
from domain.entities2.Invoices.XmlEntity import XmlEntity
from domain.entities2.strategies.taxes.ContractAmountCalculationStrategy import ContractAmountCalculationStrategy
from domain.ports.repositories.invoice_repository_port import InvoiceRepositoryPort
from domain.utils.business_constants import Business_constants
from domain.utils.constants import CatDocumentTypes, ErrorCode
from domain.validators.contract_validator import ContractValidator



class InvoiceBuilder:
    def __init__(self, data: dict, repository: InvoiceRepositoryPort):
        self.email = data.get("email", "")
        data["created_by"] = data.get("email", "developer@kodevox.com")
        self.invoice_id = data.get("invoice_id", None)
        self.iva_tax_number = data.get("iva_tax_number", "0.16")
        self.repository = repository
        
        self.aggregate = InvoiceAggregate(
            invoice=Invoices.from_dict(data),
            fixed_data=None,
            classification=None,
            details=[],
            data=data,
        )

    def with_fixed_data(self):
        payload = self.aggregate.data.get("invoice_fixed_data")
        self.aggregate.fixed_data = InvoiceFixData(**payload, created_by=self.email)
        self.aggregate.invoice.customer_id = payload["customer_id"]
        return self

    def with_details(self):
        detail_payloads = self.aggregate.data.get("invoice_details", [])

        for item in detail_payloads:
            item.update({
                "invoice_id": self.invoice_id,
                "iva_tax_number": self.iva_tax_number,
			})
            detail = map_to_detail(item, self.aggregate)
            tax_strategy = build_pipeline(subsidiary_id=self.aggregate.data.get("subsidiary_id"))
            tax_strategy.execute(context=detail)
            self.aggregate.details.append(detail)
            
        self.aggregate.calculate_invoice_total()
        self.aggregate.calculate_invoice_subtotal()
        self.aggregate.calculate_invoice_ieps()
        self.aggregate.calculate_invoice_withheld()
        self.aggregate.calculate_invoice_iva()
        return self

    def with_classification(self):
        payload = self.aggregate.data.get("invoice_classification")
        self.aggregate.classification = InvoiceClassification(**payload, created_by=self.email, invoice_id=self.invoice_id)
        return self
    
    def with_general_public(self):
        payload = self.aggregate.data.get("general_public")
        if payload and self.aggregate.fixed_data.rfc == Business_constants.RFC_GENERAL_PUBLIC:
            self.aggregate.general_public = GeneralPublic(
                **payload, document_id=self.aggregate.invoice.invoice_id, cat_document_type_id=CatDocumentTypes.FACTURA.value, created_by=self.email
                )
            
        return self
    
    def with_contracts(self):
        payload = self.aggregate.data.get("contracts", [])
        releasable_amount = 0
        
        if self.aggregate.data.get("related_cfdis"):
            invoice_ids = [related_cfdi.get("related_document_id") for related_cfdi in self.aggregate.data.get("related_cfdis", [])]
            releasable_amount = self.repository.get_releasable_subtotal_contract_by_id(invoice_ids, self.aggregate.data.get("contracts", [])[0].get("contract_id"))
        
        if len(payload) > 0:
            for item in payload:                
                contract = self.repository.get_contract_invoiced_amount(item.get("contract_id"))
                has_balance = ContractValidator.validate_balance_contract(contract, Decimal(item.get("amount_to_bill")), releasable_amount)
                
                if not has_balance:
                    raise Exception(f"{ErrorCode.CONTRACT_BALANCE_ERROR.value} {contract.get('contract_name')}")

                contract = ContractInvoice.from_dict(item)
                contract.created_by = self.email
                self.aggregate.contracts = contract
                contract_strategy = ContractAmountCalculationStrategy()
                contract_strategy.calculate(self.aggregate.contracts)
                
                return self
                
    def with_flight_fleet(self):
        payload = self.aggregate.data.get("flight_fleet", [])

        if len(payload) > 0:
            for item in payload:
                flight = FlightPlan.from_dict(item)
                flight.created_by = self.email
		
    def with_addendas(self):
        payload = self.aggregate.data.get("registers_addendas_headers", [])
        for item in payload:
            addenda_header = RegistersAddendasHeaders.from_dict(item)
            addenda_header.created_by = self.email
            self.aggregate.addendas_headers.append(addenda_header)
            
        return self

    def with_cfdi_relationship(self):
        payload = self.aggregate.data.get("related_cfdis", [])
        for item in payload:
            cfdi_relationship = CfdisRelationship.from_dict(item)
            cfdi_relationship.created_by = self.email
            cfdi_relationship.document_id = self.invoice_id
            self.aggregate.related_cfdis.append(cfdi_relationship)
            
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
