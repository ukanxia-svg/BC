import copy
import logging
from datetime import datetime, timedelta
from uuid_extensions import uuid7
from decimal import Decimal
from application.Mappers.details_mapper import map_to_detail
from application.Mappers.xml.body_mapper import map_to_body_xml
from application.Mappers.xml.electronic_postmark_mapper import map_to_electronic_postmark_xml
from application.Mappers.xml.fixed_data_mapper import map_to_fixed_data_xml
from application.Mappers.xml.general_public_mapper import map_to_general_public_xml
from application.Mappers.xml.header_mapper import map_to_header_xml
from application.factories.tax_pipeline_factory import build_pipeline
from domain.aggregates.invoice_aggregate import InvoiceAggregate
from domain.entities2.Invoices.AddendasEntity import RegistersAddendasHeaders
from domain.entities2.Invoices.CFDIRelationshipEntity import CfdisRelationship
from domain.entities2.Invoices.ContractInvoiceEntity import ContractInvoice
from domain.entities2.Invoices.ElectronicPostmarkEntity import ElectronicPostmark
from domain.entities2.Invoices.FlatFeeInvoicesEntity import FlatFeeInvoicesEntity
from domain.entities2.Invoices.GeneralPublicEntity import GeneralPublic
from domain.entities2.Invoices.InvoiceClassificationEntity import InvoiceClassification
from domain.entities2.Invoices.InvoiceEntity import Invoices
from domain.entities2.Invoices.InvoiceFixedDataEntity import InvoiceFixData
from domain.entities2.Invoices.OtherIncomesEntity import OtherIncomeInvoice
from domain.entities2.Invoices.XmlEntity import XmlEntity
from domain.entities2.strategies.taxes.ContractAmountCalculationStrategy import ContractAmountCalculationStrategy
from domain.entities2.strategies.taxes.TotalTrasladadoStrategyStrategy import TotalTrasladadoStrategy
from domain.utils.business_constants import Business_constants
from domain.utils.constants import DEFAULT_BLOCK_DAYS, DEFAULT_CREDIT_DAYS, CatDocumentTypes, CatTipoRelacionSat, ErrorCode
from domain.utils.status_enums import DocumentTypes, Generico
from domain.validators.contract_validator import ContractValidator
from domain.validators.xml_validator import XMLValidator

logger = logging.getLogger(__name__)
class InvoiceBuilder:
    def __init__(self, data: dict, repositories: dict):
        self.email = data.get("email", "")
        data["created_by"] = data.get("email", "")
        self.invoice_id = data.get("invoice_id", None)
        self.iva_tax_number = data.get("tax_number", "")
        self.repositories = repositories
        
        self.aggregate = InvoiceAggregate(
            invoice=Invoices.from_dict(data),
            fixed_data=None,
            classification=None,
            electronic_postmark=None,
            details=[],
            data=data,
        )
        
        self._initialize_dates()

    def _initialize_dates(self):
        """
        Inicializa las fechas de la factura (fecha de vencimiento y bloqueo).
        Se ejecuta automáticamente en el constructor.
        """
        base_date = datetime.now()
        customer_id = self.aggregate.data.get("invoice_fixed_data", {}).get("customer_id")
        subsidiary_id = self.aggregate.data.get("subsidiary_id")
        
        if not customer_id or not subsidiary_id:
            logger.warning(f"Missing customer_id ({customer_id}) or subsidiary_id ({subsidiary_id}), using default credit/block days")
            self.aggregate.invoice.date_maturity = base_date + timedelta(days=DEFAULT_CREDIT_DAYS)
            self.aggregate.invoice.date_block_customer = base_date + timedelta(days=DEFAULT_BLOCK_DAYS)
            return
        
        # Obtener días de crédito
        credit_days = self.repositories.get("Customer").get_credit_days_config_by_customer(
            subsidiary_id, 
            customer_id
        )
        
        if credit_days is None:
            credit_days = DEFAULT_CREDIT_DAYS
        
        self.aggregate.invoice.date_maturity = base_date + timedelta(days=credit_days)
        
        # Obtener días de bloqueo
        block_config = self.repositories.get("Customer").get_block_days_config_by_customer(
            subsidiary_id, 
            customer_id
        )
        
        if block_config:
            block_days, customer_diamond_days = block_config
            total_block_days = (block_days or 0) + (customer_diamond_days or 0)
        else:
            total_block_days = DEFAULT_BLOCK_DAYS
        
        self.aggregate.invoice.date_block_customer = base_date + timedelta(days=total_block_days)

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
            
        self.aggregate.calculate_invoice_subtotal()
        self.aggregate.calculate_invoice_ieps()
        self.aggregate.calculate_invoice_withheld()
        self.aggregate.calculate_invoice_iva()
        self.aggregate.calculate_invoice_local_tax_withheld()
        self.aggregate.calculate_invoice_discount()
        self.aggregate.calculate_invoice_total()
        return self

    def with_classification(self):
        payload = self.aggregate.data.get("invoice_classification")
        self.aggregate.classification = InvoiceClassification(**payload, created_by=self.email, invoice_id=self.invoice_id)
        return self
    
    def with_general_public(self):
        payload = self.aggregate.data.get("general_public")
        if payload and self.aggregate.fixed_data.rfc == Business_constants.RFC_GENERAL_PUBLIC:
            general_public = GeneralPublic.from_dict(payload)
            general_public.document_id=self.aggregate.invoice.invoice_id
            general_public.cat_document_type_id=CatDocumentTypes.FACTURA.value
            general_public.created_by = self.email
            self.aggregate.general_public = general_public
        return self

    def with_contracts(self):
        payload = self.aggregate.data.get("contracts", [])
        releasable_amount = 0
        
        if len(payload) > 0:
            if len(self.aggregate.data.get("related_cfdis", [])) > 0 and self.aggregate.data.get("related_cfdis", [])[0].get("cat_tiporelacion_sat_id") == CatTipoRelacionSat.REPLACE_CFDI_04.value:
                invoice_ids = [related_cfdi.get("related_document_id") for related_cfdi in self.aggregate.data.get("related_cfdis", [])]
                releasable_amount = self.repositories.get("Contract").get_releasable_subtotal_contract_by_id(invoice_ids, self.aggregate.data.get("contracts", [])[0].get("contract_id"))
        
            for item in payload:
                contract = self.repositories.get("Contract").get_contract_invoiced_amount(item.get("contract_id"))
                has_balance = ContractValidator.validate_balance_contract(contract, Decimal(item.get("amount_to_bill", 0)), releasable_amount)
                
                if not has_balance:
                    raise Exception(f"{ErrorCode.CONTRACT_BALANCE_ERROR.value} {contract.get('contract_name')}")

                contract = ContractInvoice.from_dict(item)
                contract.created_by = self.email
                self.aggregate.contracts = contract
                contract_strategy = ContractAmountCalculationStrategy()
                contract_strategy.calculate(self.aggregate.contracts)
                
                return self
		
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
            if cfdi_relationship.cat_tiporelacion_sat_id == CatTipoRelacionSat.REPLACE_CFDI_04.value:
                cfdi_relationship.is_cancellation = True
            cfdi_relationship.created_by = self.email
            cfdi_relationship.document_id = self.invoice_id
            self.aggregate.related_cfdis.append(cfdi_relationship)
            
        return self

    def with_amount_retained(self):
        amount_retained_from_details = Decimal(self.aggregate.invoice.amount_retained or "0.00")
        
        if amount_retained_from_details > 0:
            total_retained_fee = Decimal("0")
            for detail in self.aggregate.details:
                if detail.local_tax_factor:
                    total_retained_fee += Decimal(detail.local_tax_fee or "0")
            
            self.aggregate.invoice.retained_fee = total_retained_fee
        elif self.aggregate.data.get("import_retained"):
            self.aggregate.invoice.retained_fee = Decimal(self.aggregate.data.get("import_retained",{}).get("amount_retained", "0.00"))
            self.aggregate.invoice.type_retained = self.aggregate.data.get("import_retained",{}).get("type_retained", "")
            
            amount_retained_global = self.aggregate.calculate_amount_retained()
            self.aggregate.invoice.amount_retained = str(amount_retained_global.quantize(Decimal("0.01")))
            
            current_total = Decimal(self.aggregate.invoice.total or "0")
            new_total = current_total - amount_retained_global
            self.aggregate.invoice.total = str(new_total.quantize(Decimal("0.01")))
            self.aggregate.invoice.balance = str(new_total.quantize(Decimal("0.01")))
        
        return self

    def with_electronic_postmark(self):
        tracking_folio = self.repositories.get("ElectronicPostmark").get_tracking_folio_next(document_type="FACTURA")
        
        electronic_postmark = ElectronicPostmark(
            electronic_postmark_id=uuid7(),
            cat_document_type_id=DocumentTypes.FACTURA.value,
            operation_type="ALTA",
            tracking_folio=str(tracking_folio),
            object_status_id=Generico.ACTIVO.value,
            cfdi_id=self.invoice_id,
            created_by=self.email
            )
        
        self.aggregate.electronic_postmark = electronic_postmark
    
    def with_other_income(self):
        if self.aggregate.data.get("other_incomes"):
            payload = self.aggregate.data.get("other_incomes")
            for item in payload:
                other_income = OtherIncomeInvoice.from_dict(item)
                other_income.created_by = self.email
                other_income.invoice_id = self.invoice_id
                self.aggregate.other_incomes.append(other_income)
        return self

    def with_xml(self):
        #contruccion de fixData
        xml_validator = XMLValidator(self.repositories)
        zip_code  = xml_validator.get_zip_code(self.aggregate.fixed_data.rfc, self.aggregate.invoice.company_id, self.aggregate.invoice.subsidiary_id, self.aggregate.data.get("zip_code_company", ""), self.aggregate.fixed_data.cp)
        fixed_data = map_to_fixed_data_xml(self.aggregate.fixed_data)
        
        # Obtener el id externo
        id_externo = self.repositories.get("CatInvoicesOuterId").get_invoice_outer_value(self.aggregate.invoice.company_id, self.aggregate.invoice.customer_id, self.aggregate.fixed_data.cie_sap)
        
        # Calcular total traslados
        strategy_total_trasladado = TotalTrasladadoStrategy()
        total_traslados = strategy_total_trasladado.calculate(self.aggregate.invoice)
		#contruccion de header
        header = map_to_header_xml(self.aggregate)
        header.domicilio_fiscal_receptor = zip_code
        header.id_externo = id_externo
        header.total_traslados = str(total_traslados)
        header.fixed_data = fixed_data
        
		#contruccion de GeneralPublic
        if self.aggregate.general_public:
            header.data_general_data  = map_to_general_public_xml(self.aggregate.data.get("general_public", {}))
        
        # Construccion body
        body = map_to_body_xml(self.aggregate)
        
        # construccion de electronic postmark
        electronic_postmark = map_to_electronic_postmark_xml(self.aggregate)
        
        xml = XmlEntity(header=header, body=body, electronic_postmark=electronic_postmark)
        self.aggregate.xml = xml
        return self

    def with_flat_fee(self):
        if self.aggregate.data.get("flat_fees"):
            payload = copy.copy(self.aggregate.data.get("flat_fees"))
            payload.update({"created_by": self.email, "object_status_id": Generico.ACTIVO.value })
            self.aggregate.flat_flees = FlatFeeInvoicesEntity.from_dict(payload)
            return self
        
    def build(self) -> InvoiceAggregate:
        return self.aggregate
