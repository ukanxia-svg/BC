import json
import pendulum
import copy
from result import Err, Ok
from domain.utils.constants import Subsidiaries, TZ, ErrorCode, OkCode, CatDocumentTypes, CatRegimenfiscalSat, EVENT_INVOICE_BATCH, CatMetodoPagoSatIds
from domain.entities.invoice.invoices_batch import InvoicesBatch, InvoicesBatchDetail
from domain.utils.status_enums import Generico, Taxes, rfc_public, PagosCopan, Usocfdi, GeneralPublicRFC
from uuid_extensions import uuid7
from sqlalchemy import update
from domain.utils.replace_to_str import replace_to_str
from domain.repositories.base_repository import BaseRepository
from domain.repositories.catalogs.cat_tax_repository import CatTaxesRepository
from domain.repositories.catalogs.cat_invoice_subcategories_repository import (
    CatInvoiceSubTypesRepository,
)
from domain.repositories.catalogs.cat_invoice_operation_class_repository import (
    CatInvoiceOperationClassRepository,
)
from domain.repositories.companies.company import CompanyRepository
from domain.repositories.catalogs.cat_usocfdi_filter_tax_regime import (
    Cat_usocfdi_filter_tax_regime_repository,
)
from domain.repositories.catalogs.catalogs_repository import CatalogsRepository
from domain.repositories.customer.customers import CustomerRepository
from domain.entities.catalogs.cat_metodopago_sat import CatMetodoPagoSat
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_invoicing_types import CatInvoicingTypes
from domain.entities.catalogs.cat_payment_invoice import CatPaymentInvoice
from domain.entities.filter import FilterInvoicesBatch, FilterContract
from domain.repositories.electronic_postmark.electronic_postmark import (
    ElectronicPostmarkRepository,
)
from application.actions.invoice.invoice import process_invoice_data
from domain.repositories.Contract.contract import ContractRepository
from application.actions.invoice.invoice import validate_balance_contract
from decimal import Decimal, ROUND_DOWN, InvalidOperation

import logging

logger = logging.getLogger(__name__)

class InvoiceBatchRepository:
    def __init__(self, session_manager, request_id) -> None:
        self.session_manager = session_manager
        self.request_id = request_id
        self.row = None
        self.new_row = None
        self.error = ""
    
    def _process_batch_data(self, normalized_data, email):
        try:
            errors = []
            batch_config = self._get_batch_configuration(email)
            for row_batch in normalized_data.get("data", []):
                if not row_batch:
                    continue
                row_errors = self._process_single_row(row_batch, batch_config)
                errors.extend(row_errors)
            self.session_manager.session.commit()
            return errors

        except Exception as e:
            raise e

    @staticmethod
    def _get_batch_configuration(email):
        return {
            'object_status_id': Generico.ACTIVO.value,
            'subsidiary_id': Subsidiaries.NACIONAL.value,
            'created_at': pendulum.now(tz=TZ),
            'created_by': email,
            'date_batch': pendulum.now(TZ).start_of("day")
        }

    def _process_single_row(self, row_batch, batch_config):
        errors = []

        try:
            self._configure_row_data(row_batch, batch_config)
            invoices_batch_data = InvoicesBatch(**row_batch)
            self.session_manager.session.add(invoices_batch_data)

        except Exception as e:
            errors.append(f"Error al procesar batch: {str(e)}")
            return errors

        detail_errors = self._process_row_details(row_batch, batch_config)
        errors.extend(detail_errors)

        return errors

    @staticmethod
    def _configure_row_data(row_batch, batch_config):
        row_batch["object_status_id"] = batch_config['object_status_id']
        row_batch["process_type"] = 1 if row_batch.get("cost_center") else 0
        row_batch["date_batch"] = batch_config['date_batch']
        row_batch["created_at"] = batch_config['created_at']
        row_batch["created_by"] = batch_config['created_by']
        row_batch["updated_at"] = batch_config['created_at']
        row_batch["updated_by"] = batch_config['created_by']
        row_batch["subsidiary_id"] = batch_config['subsidiary_id']


    def _process_row_details(self, row_batch, batch_config):
        errors = []

        for detail in row_batch.get("batchinvoicedetaildata", []):
            if not detail:
                continue

            try:
                self._configure_detail_data(detail, row_batch, batch_config)
                invoices_batch_detail = InvoicesBatchDetail(**detail)
                self.session_manager.session.add(invoices_batch_detail)

            except Exception as e:
                errors.append(f"Error al procesar batch: {str(e)}")

        return errors

    @staticmethod
    def _configure_detail_data(detail, row_batch, batch_config):
        detail["invoice_batch_id"] = row_batch.get("invoice_batch_id")
        detail["created_at"] = batch_config['created_at']
        detail["created_by"] = batch_config['created_by']
        detail["updated_at"] = batch_config['created_at']
        detail["updated_by"] = batch_config['created_by']

    '''Proceso para crear payload de factura'''
    def _handle_final_response(self, errors, normalized_data, email):
        if errors:
            return Err(errors, details=errors)

        response = self.invoice_batch_get_ids(normalized_data, email)

        if isinstance(response, Ok):
            return Ok(response.value)
        elif isinstance(response, Err):
            return Err(f"Error occurred: {response.value}")
        else:
            return Err("Finish: Unexpected response type")

    def generate_payload(self, data):
        json_invoices = {}
        json_invoices.setdefault("invoice", [])
        solicitudes_aceptadas = {}
        error = "" 
        typeProcess = 1
        json_result = None
        try:
            for row in data.get("data", []):
                if row and (row.get("cost_center") or row.get("contract_short_name")):
                    new_row = copy.deepcopy(row)
                    new_row = self.defaultInvoiceJson(new_row)
                    row, new_row = self.dataInvoices(row, new_row)
                    row, new_row, msjError = self.customerCompany(row, new_row)
                    error = (f"{error}{msjError}")

                    row, new_row, error = self.batch_details(row, new_row, error)
                    row, new_row, error, typeProcess = self.other_validations(row, new_row, error)
                    fields_to_remove = [
                        "rfc",
                        "formapago_sat",
                        "business_area_short_name",
                        "payment_invoice_name",
                        "invoice_type_short_name",
                        "usocfdi_sat",
                        "invoice_subcat_short_name",
                        "invoice_oper_class_short_name",
                        "metodopago_short_name",
                        "customers_short_name",
                        "invoice_batch_id",
                        "object_status_id",
                        "created_at",
                        "date_batch",
                        "created_by",
                        "cp",
                        "objeto_impuesto",
                        "moneda_short_name",
                        "iva_tax_number",
                        "serie_short_name",
                        "file_name",
                        "process_type",
                        "gp_year",
                        "gp_periodicidad_sat",
                        "gp_meses_sat", "contract_short_name",
                        "related_invoice","tiporelacion_sat",
                        "amount_retained", "updated_at", "updated_by",
                        "format_stamp"
                    ]
                    for field in fields_to_remove:
                        new_row.pop(field, None)
                    logger.info(f" request_id: {self.request_id} - response:new_row: {json.dumps(new_row, indent=4, default=str)}")

                    json_invoices = self.is_payload_valid(row, new_row, solicitudes_aceptadas, json_invoices)
                    invoices_batch_data = InvoicesBatch(**row)
                    self.session_manager.session.merge(invoices_batch_data)

                else:
                    error = "Falta centro de costo o contrato, "

            json_result = json_invoices
            self.session_manager.session.commit()
        except Exception as e:
            logger.error(e, exc_info=True, stack_info=True)

        return json_result, typeProcess, solicitudes_aceptadas, error

    @staticmethod
    def is_payload_valid(row, new_row, solicitudes_aceptadas, json_invoices):
        if row["process_type"] == 2:
            solicitudes_aceptadas[row["invoice_batch_id"]] = new_row[
                "invoice_id"
            ]
            json_invoices["invoice"].append(new_row)

        return json_invoices
    
    def set_context(self, email):
        context = {
            "request_id": self.request_id,
            "email": email,
            "subsidiary_id": "",
            "event": EVENT_INVOICE_BATCH,
        }
        return context

    def invoice_batch_get_ids(self, data, email):
        totalPeticiones = len(data.get("data", []))
        try:      
            json_result, typeProcess, solicitudes_aceptadas, error = self.generate_payload(data)
            context = self.set_context(email)
            response = process_invoice_data(json_result, context)
        except Exception as e:
            logger.error(e, exc_info=True, stack_info=True)
            return Err(ErrorCode.UNEXPECTED_ERROR.value)

        logger.info(f"request_id: {self.request_id} - Respuesta: {response}")

        if typeProcess != 2:
            error = error[:-2]
            return Ok(f" {error}")

        folios = []
        if response:
            folios = [
                msg.split(": ")[1]
                for msg in response
                if ": " in msg and msg.split(": ")[0] == OkCode.INVOICE_SUCCESS.value
            ]  

            if not folios:
                return Ok("No se creo factura")

            filtered_solicitudes = [
                (key, value, folios[0])
                for key, value in solicitudes_aceptadas.items()
            ]

            feedback = {"success": len(folios), "fail": (totalPeticiones - len(folios))}
            if response:
                self.update_invoices_batch(filtered_solicitudes)
            else:
                return Ok("No one invoices created")
        elif isinstance(response, Err):
            return Err(f"Error: Problema al crear factura: {response}")
        else:
            logger.info(f"request_id: {context.get('request_id')} - Error en la respuesta: {response}")
            feedback = "Problema al crear factura"

        return Ok((folios, feedback))

    def update_invoices_batch(self, solicitudes):
        for batch_id, invoice_id, folio in solicitudes:
            if not all([batch_id, invoice_id, folio]):
                logger.warning(f"Datos de batch inválidos para actualizar: {batch_id}, {invoice_id}, {folio}")
                continue
            logger.info(f"\n request_id: {self.request_id} - batch_id: {batch_id} con  invoice_id: {invoice_id} y folio: {folio} ")
            stmt = (
                update(InvoicesBatch)
                .where(InvoicesBatch.invoice_batch_id == batch_id)
                .values(invoice_id=invoice_id, tracking_folio=folio)
            )
            self.session_manager.session.exec(stmt)
        self.session_manager.session.commit()

    @staticmethod
    def defaultInvoiceJson(new_row):
        new_row = dict(new_row)
        new_row.pop("batchinvoicedetaildata", None)
        new_row.setdefault("invoice_details", [])
        new_row.setdefault("invoice_fixed_data", {})
        new_row.setdefault("invoice_classification", {})
        new_row.setdefault("related_cfdis", [])
        new_row.setdefault("general_public", {})
        new_row.setdefault("contracts", [])
        new_row["invoice_id"] = str(uuid7())
        new_row["invoice_fixed_data"]["invoice_fixed_data_id"] = str(uuid7())
        new_row["invoice_fixed_data"]["invoice_id"] = new_row.get("invoice_id")
        new_row["invoice_classification"]["invoice_classification_id"] = str(uuid7())
        new_row["show_address_pdf"] = False
        new_row["manual_send"] = False
        new_row["objeto_impuesto"] = ""

        return new_row

    @staticmethod
    def retainedLocalDetail(detail, new_detail):
        error = ""

        tax_factor = detail.get("local_tax_factor", "")
        if tax_factor is not None and tax_factor.strip().upper() not in {"TASA", "CUOTA"}:
            error = f"{error}FACTOR_IMP_LOCAL no válido, "
        tax_type = detail.get("local_tax_type", "RETENCION")
        if tax_type is not None and tax_type.strip().upper() != "RETENCION":
            tax_type = "RETENCION"
        try:
            tax_fee = Decimal(detail.get("local_tax_fee", "0").strip())
        except (InvalidOperation, ValueError):
            tax_fee = Decimal("1")
            error = f"{error}TASA_IMP_LOCAL no válido, "
        if (tax_fee % 1 != 0) or (
                tax_factor.strip().upper() == "TASA" and not (1 <= tax_fee <= 100)
            ):
            error = f"{error}TASA_IMP_LOCAL no válido, "
        new_detail["local_tax_factor"] = detail.get("local_tax_factor", "")
        new_detail["local_tax_type"] = tax_type
        new_detail["local_tax_fee"] = detail.get("local_tax_fee", "")

        return new_detail, error

    def validateDetail(self, detail):
        columns = {
            "description": "Falta concepto",
            "cat_claveunidad_sat_id": "Calve de unidad incorrecta",
            "cat_producto_servicio_id": "producto_servicio incorrecto",
        }

        detail = self.popEmpty(detail)

        return detail, self.searchColumsInJson(detail, columns)

    def popEmpty(self, row):
        for k in row.keys():
            if not (self.is_valid_variable(row[k])):
                row[k] = ''

        return row

    def validateFixed(self, fixed):

        columns = {
            "customer_id": "No hay cliente",
            "customer_name_id": "Cliente no tiene razon social",
            "customer_address_id": "Cliente no tiene direccion",
            "cat_usocfdi_sat_id": "Uso CFDI incorrecto",
            "cat_regimenfiscal_sat_id": "No hay Régimen fiscal",
            "short_name": "Clave cliente incorrecto",
            "rfc": "RFC incorrecto",
            "name": "No hay nombre de cliente",
            "cp": "CP incorrecto",
            "country": "País incorrecto",
            "country_sat_key": "Clave de país incorrecto",
        }
        fixed = self.popEmpty(fixed)

        return fixed, self.searchColumsInJson(fixed, columns)


    def validateClassification(self, row):
        columns = {
            "invoice_classification_id": "Clasificación de factura inválido",
            "cat_invoice_type_id": "Tipo de factura inválido",
            "cat_invoice_subcategory_id": "Subcategoria de factura inválido",
            "cat_payment_invoice_id": "Pago de factura inválido",
        }

        row = self.popEmpty(row)

        return row, self.searchColumsInJson(row, columns)

    def validateGp(self, row):
        columns = {
            "cat_periodicidad_sat_id": "Periodicidad SAT incorrecto",
            "cat_meses_sat_id": "Meses SAT incorrecto", 
            "year": "Año incorrecto",
        }

        row = self.popEmpty(row)

        return row, self.searchColumsInJson(row, columns)

    def validateCompany(self, row):
        columns = {
            "company_id": "No hay compañía",
            "cat_serie_id": "Serie incorrecto",
            "business_area_id": "Area incorrecta",
            "regimen_fiscal_emisor_value": "Régimen fiscal de compañía inválido",
        }

        return self.searchColumsInJson(row, columns)

    def setTypeProcess(self, row):

        columns = {
            "tax_value": "Tasa iva incorrecto",
            "metodo_pago_value": "metodo de pago incorrecto",
            "forma_pago_value": "Forma de pago incorrecto",
            "moneda_value": "Moneda incorrecta",
            "subsidiary_id": "sucursal incorrecta",
        }

        return self.searchColumsInJson(row, columns)

    @staticmethod
    def searchColumsInJson(row, columns):
        val = ""
        for key, column in columns.items():
            if not row.get(key):
                val += f" {column}, "

        return val

    def customerData(self, row, new_row, customer_entity):
        cat_repository = CatalogsRepository(session_manager=self.session_manager)
        logger.info(f"request_id: {self.request_id} - Datos cliente {customer_entity}")

        self._set_basic_customer_data(row, new_row, customer_entity)

        if self._is_public_customer(customer_entity.rfc):
            self._process_public_customer(row, new_row, customer_entity, cat_repository)
        else:
            self._process_private_customer(new_row, customer_entity)

        self._set_common_address_data(new_row, customer_entity)

        return row, new_row

    @staticmethod
    def _set_basic_customer_data(row, new_row, customer_entity):
        row["customer_id"] = customer_entity.customer_id
        row["customer_name_id"] = customer_entity.customer_name_id
        row["customer_address_id"] = customer_entity.customer_address_id
        row["cat_regimenfiscal_sat_id"] = customer_entity.cat_regimenfiscal_sat_id

        fixed_data = new_row["invoice_fixed_data"]
        fixed_data["customer_id"] = customer_entity.customer_id
        fixed_data["customer_name_id"] = customer_entity.customer_name_id
        fixed_data["customer_address_id"] = customer_entity.customer_address_id
        fixed_data["cat_regimenfiscal_sat_id"] = customer_entity.cat_regimenfiscal_sat_id
        fixed_data["regimen_fiscal_value"] = customer_entity.regimenfiscal_sat
        fixed_data["name"] = customer_entity.customer_name
        fixed_data["rfc"] = customer_entity.rfc
        fixed_data["short_name"] = customer_entity.clave_corta
        fixed_data["locality"] = customer_entity.locality
        fixed_data["cie_sap"] = getattr(customer_entity, "cie_sap", "") or ""
        fixed_data["borough"] = customer_entity.borough
        fixed_data["state"] = customer_entity.state
        fixed_data["street"] = customer_entity.street
        fixed_data["neighborhood"] = customer_entity.neighborhood
        fixed_data["usocfdi_sat"] = row.get("usocfdi_sat")

    @staticmethod
    def _is_public_customer(rfc):
        normalized_rfc = (rfc or "").replace("-", "").strip().upper()
        return normalized_rfc in {r.replace("-", "").strip().upper() for r in rfc_public}

    def _process_public_customer(self, row, new_row, customer_entity, cat_repository):
        self._initialize_general_public_data(new_row)
        self._set_public_customer_zip_code(new_row)

        if row.get("gp_periodicidad_sat"):
            self._process_periodicidad_data(row, new_row, customer_entity, cat_repository)

        self._process_meses_data(row, new_row, customer_entity, cat_repository)
        self._finalize_public_customer_data(new_row, customer_entity, row)

    @staticmethod
    def _initialize_general_public_data(new_row):
        new_row['general_public']['perioricidad_value'] = ''
        new_row['general_public']['meses_value'] = ''
        new_row['general_public']['year'] = ''

    @staticmethod
    def _set_public_customer_zip_code(new_row):
        new_row["invoice_fixed_data"]["cp"] = new_row.get("zip_code_company") if new_row.get("zip_code_company") else ""

    def _process_periodicidad_data(self, row, new_row, customer_entity, cat_repository):
        periodicidad_data = cat_repository.get_cat_periodicidad_data_by_periodicidad_sat(
            row["gp_periodicidad_sat"]
        )

        if customer_entity.rfc == GeneralPublicRFC.NACIONAL.value:
            self._handle_periodicidad_for_xaxx(row, new_row, periodicidad_data)

        self._set_regimen_fiscal_by_periodicidad(row, new_row)

    def _handle_periodicidad_for_xaxx(self, row, new_row, periodicidad_data):
        if periodicidad_data:
            row["cat_periodicidad_sat_id"] = periodicidad_data.cat_periodicidad_sat_id
            new_row['general_public']['cat_periodicidad_sat_id'] = periodicidad_data.cat_periodicidad_sat_id
            new_row['general_public']['perioricidad_value'] = row.get("gp_periodicidad_sat")
        else:
            logger.info(f"request_id: {self.request_id} - response: No hay datos para periodicidad")

    def _set_regimen_fiscal_by_periodicidad(self, row, new_row):
        try:
            value = row.get("gp_periodicidad_sat", "")
            if self._is_incorporacion_fiscal_value(value):
                self._set_incorporacion_fiscal(row, new_row)
            else:
                self._set_sin_obligaciones_fiscales(row, new_row)
        except ValueError:
            logger.warning(f"Valor no válido en gp_periodicidad_sat: {row.get('gp_periodicidad_sat')}")

    @staticmethod
    def _is_incorporacion_fiscal_value(value):
        return str(value).isdigit() and int(value) == 5 or "5" in str(value)

    @staticmethod
    def _set_incorporacion_fiscal(row, new_row):
        new_row["invoice_fixed_data"]["cat_regimenfiscal_sat_id"] = CatRegimenfiscalSat.INCORPORACIÓN_FISCAL.value
        new_row["invoice_fixed_data"]["regimen_fiscal_value"] = "621"
        row["cat_regimenfiscal_sat_id"] = CatRegimenfiscalSat.INCORPORACIÓN_FISCAL.value

    @staticmethod
    def _set_sin_obligaciones_fiscales(row, new_row):
        new_row["invoice_fixed_data"]["cat_regimenfiscal_sat_id"] = CatRegimenfiscalSat.SIN_OBLIGACIONES_FISCALES.value
        new_row["invoice_fixed_data"]["regimen_fiscal_value"] = "616"
        row["cat_regimenfiscal_sat_id"] = CatRegimenfiscalSat.SIN_OBLIGACIONES_FISCALES.value

    @staticmethod
    def _process_meses_data(row, new_row, customer_entity, cat_repository):
        if not (row.get("gp_meses_sat") and customer_entity.rfc == GeneralPublicRFC.NACIONAL.value):
            return

        meses_data = cat_repository.get_cat_meses_data_by_meses_sat(row["gp_meses_sat"])
        if meses_data:
            row["cat_meses_sat_id"] = meses_data.cat_meses_sat_id
            new_row['general_public']['cat_meses_sat_id'] = meses_data.cat_meses_sat_id
            new_row['general_public']['meses_value'] = row.get("gp_meses_sat")

    @staticmethod
    def _finalize_public_customer_data(new_row, customer_entity, row):
        new_row['general_public']['general_public_id'] = str(uuid7())

        if customer_entity.rfc == GeneralPublicRFC.NACIONAL.value:
            new_row['general_public']['year'] = row.get("gp_year")
            new_row['cat_metodopago_sat_id'] = PagosCopan.UNA_SOLA_EXHIBICION.value
            new_row['metodo_pago_value'] = "PUE"

        new_row['general_public']['document_id'] = new_row.get("invoice_id")
        new_row['general_public']['cat_document_type_id'] = CatDocumentTypes.FACTURA.value
        new_row["invoice_fixed_data"]["cat_usocfdi_sat_id"] = Usocfdi.SIN_EFECTOS_FISCALES.value
        row["cat_usocfdi_id"] = Usocfdi.SIN_EFECTOS_FISCALES.value
        new_row["invoice_fixed_data"]["usocfdi_sat"] = "S01"

    @staticmethod
    def _process_private_customer(new_row, customer_entity):
        new_row["invoice_fixed_data"]["cp"] = customer_entity.zip_code

    @staticmethod
    def _set_common_address_data(new_row, customer_entity):
        fixed_data = new_row["invoice_fixed_data"]
        fixed_data["outdoor_number"] = customer_entity.outdoor_number
        fixed_data["indoor_number"] = customer_entity.indoor_number
        fixed_data["country"] = customer_entity.country
        fixed_data["country_sat_key"] = customer_entity.sat_key
        fixed_data["domicilio"] = ""


    def detailsData(self, detail, new_detail):
        discount = str(self.truncate(Decimal(detail.get("discount")), 6)) if Decimal(detail.get("discount", 0)) > 0 else "0"
        new_detail["invoice_detail_id"] = str(uuid7())
        new_detail["decimals"] = "4"
        new_detail["quantity"] = str(self.truncate(Decimal(detail.get("quantity")), 3))
        new_detail["clave_unidad_value"] = detail.get("claveunidad_sat")
        new_detail["discount"] = discount
        new_detail["producto_servicio_value"] = detail.get("cat_producto_servicio")
        new_detail["unit_price"] = str(self.truncate(Decimal(detail.get("unit_price")), 4))
        new_detail["description"] = detail.get("description") 
        new_detail["cuenta_predial_numero"] = detail.get("cuenta_predial_numero") or ""
        if detail.get("cost_center"):
            new_detail["cost_center"] = detail.get("cost_center")

        return new_detail

    def calculateTotal(self, detail):

        quantity = Decimal(detail.get("quantity", 0))
        unit_price = Decimal(detail.get("unit_price", 0.0))
        discount = Decimal(detail.get("discount", 0.0))
        subtotal = (quantity * unit_price) - discount
        detail["subtotal"] = Decimal(self.truncate(subtotal, 6))

        return detail, subtotal, discount

    def searchTasa(self, detail, new_detail):
        try:
            error = ''
            whitehald_repository = CatTaxesRepository(model=None, session=self.session_manager)
            if detail.get("withheld_iva_tax_number") not in [None, "0", 0, ""] and detail.get("ieps_tax_number") not in [None, "0", 0, ""]:
                error = 'El concepto tiene IVA_IEPS Y TASAIVARETENIDO, '
            elif detail.get("withheld_iva_tax_number") not in [None, "0", 0, ""]:
                filter_tax = FilterInvoicesBatch(
                    subsidiary_id=Subsidiaries.NACIONAL.value,
                    cat_type_tax_id=Taxes.RETENIDO.value,
                    tax_number=detail["withheld_iva_tax_number"],
                )
                whitehald_result = whitehald_repository.get_tax_by_subsidiary(filter_tax)
                whitehald_data = self.transform_result(whitehald_result)
                if whitehald_data:
                    detail["withheld_iva_cat_taxes_id"] = whitehald_data["cat_tax_id"]
                    new_detail["withheld_iva_cat_taxes_id"] = whitehald_data["cat_tax_id"]
                    new_detail["iva_amount_withheld"] = detail.get("withheld_iva_tax_number")
                    detail["iva_amount_withheld"] = Decimal(detail.get("withheld_iva_tax_number", 0.0)) * detail["subtotal"]
                else:
                    error = (f"Tasa iva retenido no válido({detail.get('withheld_iva_tax_number')}), ")
                    logger.info(f"request_id: {self.request_id} - response: Tasa iva retenido no válido")
            elif detail.get("ieps_tax_number") not in [None, "0", 0, ""]:
                filter_tax = FilterInvoicesBatch(
                    subsidiary_id=Subsidiaries.NACIONAL.value,
                    cat_type_tax_id=Taxes.IEPS.value,
                    tax_number=detail["ieps_tax_number"],
                )
                ieps_result = whitehald_repository.get_tax_by_subsidiary(filter_tax)
                ieps_data = self.transform_result(ieps_result)
                if ieps_data:
                    detail["ieps_cat_taxes_id"] = ieps_data["cat_tax_id"]
                    new_detail["ieps_cat_taxes_id"] = ieps_data["cat_tax_id"]
                    new_detail["ieps_amount"] = detail.get("ieps_tax_number")
                    detail["ieps_amount"] = Decimal(detail.get("ieps_tax_number", 0.0)) * detail["subtotal"]
                else:
                    error = (f"{error}Tasa IEPS no válido({detail.get('ieps_tax_number')}), ")
                    logger.info(f"request_id: {self.request_id} - response: Tasa IEPS no válido")
        except Exception as e:
            logger.error(f"request_id: {self.request_id} - response: {e}", exc_info=True, stack_info=True)
            return Err(ErrorCode.UNEXPECTED_ERROR.value)

        return detail, new_detail, error

    def dataInvoices(self, row, new_row):
        try:
            repositories = self._initialize_repositories()
            self._set_basic_row_data(new_row)

            self._process_tax_data(row, new_row, repositories)
            self._process_payment_method_data(row, new_row, repositories)
            self._process_currency_data(row, new_row, repositories)
            self._process_usocfdi_data(row, new_row, repositories)
            self._process_invoice_classification_data(row, new_row, repositories)
            self._process_payment_invoice_data(row, new_row, repositories)

        except Exception as e:
            logger.error(e, exc_info=True, stack_info=True)
            return Err(ErrorCode.UNEXPECTED_ERROR.value)

        return row, new_row

    def _initialize_repositories(self):
        return {
            'repository': BaseRepository(model=None, session=self.session_manager.session),
            'cat_tax_repository': CatTaxesRepository(model=None, session=self.session_manager),
            'cat_invoice_type_repository': CatInvoiceSubTypesRepository(model=None, session=self.session_manager),
            'cat_invoice_operation_repository': CatInvoiceOperationClassRepository(model=None, session=self.session_manager),
            'usocfdi_repository': Cat_usocfdi_filter_tax_regime_repository(session_manager=self.session_manager),
            'cat_repository': CatalogsRepository(session_manager=self.session_manager)
        }

    @staticmethod
    def _set_basic_row_data(new_row):
        new_row.update({
            'cost_center': new_row.get("cost_center", "") or "",
            "serie_value": new_row.get("serie_short_name", "") or "",
        })

    def _process_tax_data(self, row, new_row, repositories):
        if not row.get("iva_tax_number"):
            return

        filter_tax = FilterInvoicesBatch(
            subsidiary_id=Subsidiaries.NACIONAL.value,
            cat_type_tax_id=Taxes.IVA.value,
            tax_number=row["iva_tax_number"],
        )

        iva_result = repositories['cat_tax_repository'].get_tax_by_subsidiary(filter_tax)
        iva_data = self.transform_result(iva_result)

        if iva_data:
            self._set_tax_data(row, new_row, iva_data)
        else:
            logger.info(f"request_id: {self.request_id} - response: No hay datos para IVA")

    @staticmethod
    def _set_tax_data(row, new_row, iva_data):
        row["iva_cat_taxes_id"] = iva_data["cat_tax_id"]
        new_row.update({
            "iva_cat_taxes_id": iva_data["cat_tax_id"],
            "IVA": str(iva_data["tax_percentage"]),
            "tax_value": str(iva_data["tax_percentage"]),
            "tax_number": str(iva_data["tax_number"]),
            "objeto_impuesto": iva_data["objeto_impuesto"],
        })

    @staticmethod
    def _process_payment_method_data(row, new_row, repositories):
        if not row.get("metodopago_short_name"):
            return

        metodoPago_data = repositories['repository'].find_by_short_name(
            CatMetodoPagoSat, row["metodopago_short_name"]
        )

        if metodoPago_data:
            row["cat_metodopago_sat_id"] = metodoPago_data.cat_metodopago_sat_id
            new_row["cat_metodopago_sat_id"] = metodoPago_data.cat_metodopago_sat_id
            new_row["metodo_pago_value"] = metodoPago_data.short_name

    @staticmethod
    def _process_currency_data(row, new_row, repositories):
        if not row.get("moneda_short_name"):
            return

        moneda_data = repositories['repository'].find_by_short_name(
            CatMonedaSat, row["moneda_short_name"]
        )

        if moneda_data:
            row["cat_moneda_sat_id"] = moneda_data.cat_moneda_sat_id
            new_row["cat_moneda_sat_id"] = moneda_data.cat_moneda_sat_id
            new_row["moneda_value"] = row.get("moneda_short_name")

    @staticmethod
    def _process_usocfdi_data(row, new_row, repositories):
        if not row.get("usocfdi_sat"):
            return

        usocfdi_data = repositories['usocfdi_repository'].get_usocfdi_data_by_usocfdi(
            row["usocfdi_sat"]
        )

        if usocfdi_data:
            row["cat_usocfdi_id"] = usocfdi_data.cat_usocfdi_sat_id
            new_row["invoice_fixed_data"]["cat_usocfdi_sat_id"] = usocfdi_data.cat_usocfdi_sat_id

    def _process_invoice_classification_data(self, row, new_row, repositories):
        if not row.get("invoice_type_short_name"):
            return

        typeInvoice_data = repositories['repository'].find_by_short_name(
            CatInvoicingTypes, row["invoice_type_short_name"]
        )

        if not typeInvoice_data.cat_invoice_type_id:
            logger.info(f" request_id: {self.request_id} - response: No se encontro tipo de factura")
            return

        self._set_invoice_type_data(row, new_row, typeInvoice_data)
        self._process_invoice_subcategory_data(row, new_row, repositories)

    @staticmethod
    def _set_invoice_type_data(row, new_row, typeInvoice_data):
        row["cat_invoice_type_id"] = typeInvoice_data.cat_invoice_type_id
        new_row["invoice_classification"]["cat_invoice_type_id"] = typeInvoice_data.cat_invoice_type_id

    def _process_invoice_subcategory_data(self, row, new_row, repositories):
        if not row.get("invoice_subcat_short_name"):
            return

        filter_subType = FilterInvoicesBatch(
            cat_invoice_type_id=row["cat_invoice_type_id"],
            short_name=row["invoice_subcat_short_name"],
        )

        subType_result = repositories['cat_invoice_type_repository'].get_invoice_type_by_filters(filter_subType)
        subType_data = self.transform_result(subType_result)

        if not subType_data:
            logger.info(f"request_id: {self.request_id} - response: No se encontro subtipo de factura")
            return

        self._set_invoice_subcategory_data(row, new_row, subType_data)
        self._process_invoice_operation_class_data(row, new_row, repositories)

    @staticmethod
    def _set_invoice_subcategory_data(row, new_row, subType_data):
        row["cat_invoice_subcategory_id"] = subType_data["cat_invoice_subcategory_id"]
        new_row["invoice_classification"]["cat_invoice_subcategory_id"] = subType_data["cat_invoice_subcategory_id"]


    def _process_invoice_operation_class_data(self, row, new_row, repositories):
        if not row.get("invoice_oper_class_short_name"):
            return

        filter_operation = FilterInvoicesBatch(
            cat_invoice_subcategory_id=row["cat_invoice_subcategory_id"],
            short_name=row["invoice_oper_class_short_name"],
        )

        operation_result = repositories['cat_invoice_operation_repository'].get_invoice_opration_class_by_filters(filter_operation)
        operation_data = self.transform_result(operation_result)

        if operation_data:
            self._set_invoice_operation_class_data(row, new_row, operation_data)
        else:
            logger.info(f"request_id: {self.request_id} - response: No se encontro opration class")

    @staticmethod
    def _set_invoice_operation_class_data(row, new_row, operation_data):
        row["cat_invoice_operation_class_id"] = operation_data["cat_invoice_operation_class_id"]
        new_row["invoice_classification"]["cat_invoice_operation_class_id"] = operation_data["cat_invoice_operation_class_id"]

    @staticmethod
    def _process_payment_invoice_data(row, new_row, repositories):
        if not row.get("payment_invoice_name"):
            return

        paymentInvoice_data = repositories['repository'].find_data_by_name(
            CatPaymentInvoice, row["payment_invoice_name"]
        )

        if paymentInvoice_data.cat_payment_invoice_id:
            row["cat_payment_invoice_id"] = paymentInvoice_data.cat_payment_invoice_id
            new_row["invoice_classification"]["cat_payment_invoice_id"] = paymentInvoice_data.cat_payment_invoice_id


    def customerCompany(self, row, new_row):
        try:

            repositories = self._initialize_customer_company_repositories()
            error_accumulator = []

            company_error = self._process_company_data(row, new_row, repositories)
            error_accumulator.append(company_error)

            customer_error = self._process_customer_data(row, new_row, repositories)
            error_accumulator.append(customer_error)

            payment_error = self._process_payment_form_data(row, new_row, repositories)
            error_accumulator.append(payment_error)

            final_error = "".join(filter(None, error_accumulator))

        except Exception as e:
            logger.error(e, exc_info=True, stack_info=True)
            return Err(ErrorCode.UNEXPECTED_ERROR.value)

        return row, new_row, final_error
    
    def _incorrect_zip_code(self, cp, rfc):
        if self._is_public_customer(rfc):
            return False
        return not (cp and cp.isdigit() and len(cp) == 5)

    def _initialize_customer_company_repositories(self):
        return {
            'company_repository': CompanyRepository(model=None, session=self.session_manager),
            'customer_repository': CustomerRepository(session_manager=self.session_manager),
            'cat_repository': CatalogsRepository(session_manager=self.session_manager)
        }

    def _process_company_data(self, row, new_row, repositories):
        if not self._has_required_company_fields(row):
            return "Falta RI y/o área de negocio, "

        filter_company = self._create_company_filter(row)
        company_data = repositories['company_repository'].get_company_by_invoice_batch(filter_company)
        logger.info(f"request_id: {self.request_id} - Datos de compañia: {company_data}")

        if not company_data:
            return "No se encontró compañia y/o área de negocio y/o serie, "

        return self._handle_company_data_result(company_data, row, new_row)

    @staticmethod
    def _has_required_company_fields(row):
        return row.get("ri") and row.get("business_area_short_name")

    @staticmethod
    def _create_company_filter(row):
        return FilterInvoicesBatch(
            short_name=row.get("business_area_short_name", ""),
            cat_series=row.get("serie_short_name", "") or "",
            ri=row.get("ri", ""),
        )

    def _handle_company_data_result(self, company_data, row, new_row):
        if not self._is_valid_company_data(company_data):
            return str(company_data)

        self._set_company_data(company_data, row, new_row)
        validation_error = self.validateCompany(new_row)
        return validation_error

    @staticmethod
    def _is_valid_company_data(company_data):
        return isinstance(company_data, dict) and company_data.get("company_id", "")

    @staticmethod
    def _set_company_data(company_data, row, new_row):
        row["company_id"] = company_data.get("company_id")
        row["cat_serie_id"] = company_data.get("cat_serie_id")
        row["business_area_id"] = company_data.get("business_area_id")

        new_row["company_id"] = company_data.get("company_id")
        new_row["ri"] = company_data.get("ri")
        new_row["cat_serie_id"] = company_data.get("cat_serie_id")
        new_row["business_area_id"] = company_data.get("business_area_id")
        new_row["zip_code_company"] = company_data.get("zip_code")
        new_row["regimen_fiscal_emisor_value"] = company_data.get("regimen_fiscal")
        new_row["sender_address_id"] = company_data.get("sender_address_id") if company_data.get("sender_address_id") != "None" else ""


    def _process_customer_data(self, row, new_row, repositories):
        if not row.get("customers_short_name"):
            return "Falta ID de cliente, "

        filter_customer = self._create_customer_filter(row)
        customer_data = repositories['customer_repository'].get_customers_data_by_short_name(filter_customer)

        if not customer_data:
            logger.info(f"request_id: {self.request_id} - response: No se encontró cliente")
            return " No se encontró cliente(Revisa ID, RFC o CP (columna A, B y W)), "

        cusomter_row = customer_data[0]
        msj = None
        cusomter_row, msj = self._process_customer_data_query(customer_data, row.get("cp"))
        if msj:
            return msj
    
        return self._handle_customer_data_result(row, new_row, cusomter_row)

    @staticmethod
    def _process_customer_data_query(customer_data, cp):
        """
        Valida resultados de cliente para seleccionar direccion
        1. Si no hay razon social ni dirección preferente se valida que no haya más de un CP
        2. Si no hay razon social preferente pero hay dirección preferente se selecciona esa dirección
        3. Se valida que haya alguna dirección con CP no nulo

        Args:
            customer_data: lista de objetos con atributos zip_code, rs_pref, address_pref

        Returns:
            tuple: (row_selected, feedback) 
        """

        feedback = None
        row_selected = customer_data[0]

        all_rs_pref_null = all(row.rs_pref is None for row in customer_data)
        all_address_pref_null = all(row.address_pref is None for row in customer_data)
        all_cp_null = all(row.zip_code is None for row in customer_data)

        if all_cp_null:
            return row_selected, "No hay código postal para este cliente, "

        if all_rs_pref_null:
            if all_address_pref_null and not cp:
                zip_codes = {row.zip_code for row in customer_data if row.zip_code not in (None, "0")}
                if len(zip_codes) > 1:
                    feedback = f"Hay más de un código postal para este cliente({', '.join(sorted(zip_codes))}), "
            else:
                row_selected = next(
                    (row for row in customer_data if row.address_pref is not None and row.zip_code not in (None, "0")),
                    row_selected
                )
        else:
            razon_pref = row_selected.customer_name_id
            if all_address_pref_null and not cp:
                zip_codes = {row.zip_code for row in customer_data if row.customer_name_id == razon_pref and row.zip_code not in (None, "0")}
                if len(zip_codes) > 1:
                    feedback = f"Hay más de un código postal para este cliente({', '.join(sorted(zip_codes))}), "

        return row_selected, feedback

    @staticmethod
    def _create_customer_filter(row):
        return FilterInvoicesBatch(
            short_name=row["customers_short_name"],
            rfc=row["rfc"],
            cp=row.get("cp", "")
        )

    def _handle_customer_data_result(self, row, new_row, customer_data):
        row, new_row = self.customerData(row, new_row, customer_data)

        new_row["invoice_fixed_data"], fixed_error = self.validateFixed(
            new_row.get("invoice_fixed_data", {})
        )

        error_accumulator = [fixed_error]

        if self._is_general_public_customer(customer_data):
            gp_error = self._validate_general_public_data(new_row)
            error_accumulator.append(gp_error)

        return "".join(filter(None, error_accumulator))

    @staticmethod
    def _is_general_public_customer(customer_data):
        return customer_data.rfc == GeneralPublicRFC.NACIONAL.value

    def _validate_general_public_data(self, new_row):
        new_row["general_public"], gp_error = self.validateGp(
            new_row.get("general_public", {})
        )
        return gp_error


    def _process_payment_form_data(self, row, new_row, repositories):
        self._set_payment_form_for_ppd(row)

        if not row.get("formapago_sat"):
            return ""

        formaPago_data = repositories['cat_repository'].get_formapago_data_by_formapago_sat(
            row["formapago_sat"]
        )

        if formaPago_data:
            self._set_payment_form_data(row, new_row, formaPago_data)

        return self._validate_pue_payment_form(new_row)

    @staticmethod
    def _set_payment_form_for_ppd(row):
        if row.get("metodopago_short_name") == CatMetodoPagoSatIds.PPD.name:
            row["formapago_sat"] = "99"

    @staticmethod
    def _set_payment_form_data(row, new_row, formaPago_data):
        row["cat_formapago_sat_id"] = formaPago_data.cat_formapago_sat_id
        new_row["cat_formapago_sat_id"] = formaPago_data.cat_formapago_sat_id
        new_row["forma_pago_value"] = formaPago_data.formapago_sat


    def _validate_pue_payment_form(self, new_row):
        if self._is_invalid_pue_payment_combination(new_row):
            return " Forma de pago 99 no es valida para facturas PUE, "
        return ""

    @staticmethod
    def _is_invalid_pue_payment_combination(new_row):
        return (new_row.get("metodo_pago_value") == "PUE" and 
                new_row.get("forma_pago_value") == "99")

    def get_clave_unidad(self, detail, new_detail):
        cat_repository = CatalogsRepository(session_manager=self.session_manager)
        if detail.get("claveunidad_sat"):
            claveUnidad_data = cat_repository.get_clave_unidad_data_by_clave_unidad(
                detail["claveunidad_sat"]
            )
            if claveUnidad_data:
                detail["cat_claveunidad_sat_id"] = (
                    claveUnidad_data.cat_claveunidad_sat_id
                )
                new_detail["cat_claveunidad_sat_id"] = (
                    claveUnidad_data.cat_claveunidad_sat_id
                )
                new_detail["unidad_medida_m_u"] = (
                    claveUnidad_data.description
                )
            else:
                logger.info(f"request_id: {self.request_id} - response: No se encontro clave unidad")
        return detail, new_detail

    def get_producto_servicio(self, detail, new_detail):
        cat_repository = CatalogsRepository(session_manager=self.session_manager)
        if detail.get("cat_producto_servicio"):
            producto_data = cat_repository.get_productoServicio_data_by_productoServicio(
                detail["cat_producto_servicio"]
            )
            if producto_data:
                detail["cat_producto_servicio_id"] = (
                    producto_data.cat_producto_servicio_id
                )
                new_detail["cat_producto_servicio_id"] = (
                    producto_data.cat_producto_servicio_id
                )
            else:
                logger.info(f"request_id: {self.request_id} - response: No se encontro producto servicio")
        return detail, new_detail

    def batch_details(self, row, new_row, error):
        subtotal = 0
        total_discount = 0
        iva_tax_number = Decimal(new_row.get("tax_number", 0.0))
        monto_retenido = Decimal(0.0)
        tasa = {"tasa": "", "value": ""}
        primerConcepto = True
        for detail in row.get("batchinvoicedetaildata", []):
            if detail:
                new_detail = {}
                msjErrorDetail = ""
                detail, new_detail = self.get_clave_unidad(detail, new_detail)
                detail, new_detail = self.get_producto_servicio(detail, new_detail)
                new_detail = self.detailsData(detail, new_detail)
                detail, new_detail, error= self.predial_and_description(detail, new_detail, error)
                new_detail["objeto_impuesto"] = new_row["objeto_impuesto"]
                try:
                    (
                        detail, tasa, monto_retenido, new_detail,
                        error, msjErrorDetail, subtotal, total_discount,
                    ) = self.calculate_tax(
                        row, detail, new_detail, tasa, primerConcepto,
                        iva_tax_number, subtotal, total_discount, monto_retenido, error, msjErrorDetail
                    )
                except ValueError as e:
                    logger.error(f"Error al desempaquetar calculate_tax: {e}")
                    error = f"{error} Error en cálculo de impuestos, "

                new_detail, msjValidate = self.validateDetail(new_detail)
                msjErrorDetail = f"{msjErrorDetail}{msjValidate}"
                error = f"{error}{msjValidate}"
                if msjErrorDetail == "":
                    detail["process_type"] = 2
                else:
                    detail["process_type"] = 3
                primerConcepto = False
                new_row = dict(new_row)
                new_row["invoice_details"].append(new_detail)
                invoices_batch_detail = InvoicesBatchDetail(**detail)
                self.session_manager.session.merge(invoices_batch_detail)
        new_row["subTotal"] = str(self.truncate(subtotal, 6))
        ivaAmount = subtotal * iva_tax_number
        new_row["total"] = str(self.truncate((subtotal + ivaAmount - monto_retenido), 6))
        new_row["discount"] = str(total_discount)

        return row, new_row, error

    @staticmethod
    def predial_and_description(detail, new_detail, error):
        predial = new_detail.get("cuenta_predial_numero")
        if predial and not str(predial).strip().isdigit():
            error = f"{error}Cuenta predial(Columna AC) debe ser numerico, "
        if len(detail.get("description", "")) > 1000:
            msjErrorDetail = "La descripcion del concepto supera 1,000 caracteres, "
            if msjErrorDetail not in error:
                error = f"{error}{msjErrorDetail}"

        return detail, new_detail, error

    def calculate_tax(self, row, detail, new_detail, tasa, primerConcepto, 
            iva_tax_number, subtotal, total_discount, monto_retenido, error, msjErrorDetail
        ):
        detail, subtotalDetail, discount = self.calculateTotal(detail)
        monto_retenido_detail = Decimal(0.0)
        ieps_tax_number = detail.get("ieps_tax_number")
        detail["ieps_tax_number"] = ieps_tax_number if ieps_tax_number else row.get("ieps_tax_number", 0)
        detail, new_detail, tasa, monto_retenido, msjErrorTasa = self.process_tax_rate(
            row, detail, new_detail, tasa, primerConcepto, monto_retenido
        )
        if msjErrorTasa and msjErrorTasa not in error:
            msjErrorDetail = msjErrorTasa
            error = f"{error}{msjErrorDetail}"
        if detail.get("local_tax_factor") or detail.get("local_tax_type") or detail.get("local_tax_fee"):
            new_detail, msjErrorTax = self.retainedLocalDetail(detail, new_detail)
            msjErrorDetail = f"{msjErrorDetail}{msjErrorTax}"
            error = f"{error}{msjErrorTax}"
        detail["iva_amount"] = detail["subtotal"] * iva_tax_number
        detail["total"] = detail["subtotal"] + detail["iva_amount"] - monto_retenido_detail
        subtotal += subtotalDetail - discount
        total_discount += discount

        return detail, tasa, monto_retenido, new_detail, error, msjErrorDetail, subtotal, total_discount

    def process_tax_rate(self, row, detail, new_detail, tasa, primerConcepto, monto_retenido):
        if not (detail.get("withheld_iva_tax_number") or detail.get("ieps_tax_number") or tasa.get("tasa")):
            return detail, new_detail, tasa, monto_retenido, ''

        newTasa = "IEPS" if detail.get("ieps_tax_number") else "IVA RETENIDO"
        msjErrorTasa = self._validate_tasa(detail, tasa, primerConcepto, newTasa, row, new_detail)

        monto_retenido += Decimal(detail.get("iva_amount_withheld", 0.0))
        return detail, new_detail, tasa, monto_retenido, msjErrorTasa

    def _validate_tasa(self, detail, tasa, primerConcepto, newTasa, row, new_detail):
        """Valida reglas de TASA y devuelve mensaje de error"""
        if not tasa.get("tasa", ""):
            self._assign_tasa(detail, tasa, newTasa)
            if not primerConcepto and tasa["tasa"] == "IEPS":
                return "No se le asigno TASA a todos los conceptos, "

        if detail.get("withheld_iva_tax_number") and detail.get("ieps_tax_number"):
            return "La facura tiene IVA_IEPS y TASAIVARETENIDO, "

        if tasa.get("tasa") != newTasa:
            return f"Los valores TASA {tasa.get('tasa')} de conceptos no coiciden, "

        if self._is_valid_ieps_tasa(detail, tasa, row):
            detail, new_detail, msjErrorTasa = self.searchTasa(detail, new_detail)
            return msjErrorTasa or ""

        return f"Hay varios valores para TASA {tasa.get('tasa')}, "

    def _assign_tasa(self, detail, tasa, newTasa):
        tasa["tasa"] = newTasa
        tasa["value"] = detail.get("ieps_tax_number") or detail.get("withheld_iva_tax_number")

    def _is_valid_ieps_tasa(self, detail, tasa, row):
        """Extrae condición booleana compleja en función con nombre descriptivo"""
        ieps_tax_detail = Decimal(detail.get("ieps_tax_number", 0.0))
        ieps_tax_row = Decimal(row.get("ieps_tax_number", detail.get("ieps_tax_number", 0.0)))
        tasa_value = Decimal(tasa.get("value", 0.0))
        has_withheld_iva_tax = bool(detail.get("withheld_iva_tax_number"))
        ieps_tax_matches = (ieps_tax_detail == ieps_tax_row)
        tasa_value_matches = (tasa_value == ieps_tax_detail)
        return (ieps_tax_matches and tasa_value_matches) or has_withheld_iva_tax

    def other_validations(self, row, new_row, error):
        msjError = ''
        new_row["invoice_classification"], msjError = (
            self.validateClassification(
                new_row.get("invoice_classification", {})
            )
        )
        error = (f"{error}{msjError}")
        row, new_row, error = self.get_moneda(row, new_row, error)
        row, new_row, error = self.validations_for_details(row, new_row, error)
        msjError = self.setTypeProcess(new_row)
        error = (f"{error}{msjError}")
        typeProcess = 2 if error == "" else 3
        row["process_type"] = typeProcess

        return row, new_row, error, typeProcess

    @staticmethod
    def get_moneda(row, new_row, error):
        if row.get("moneda_short_name", "") and row.get("moneda_short_name", "").upper() != "MXN":
            msjError = ( "" 
                if Decimal(row.get("exchange_rate", "0")) > 0 and 
                Decimal(row.get("exchange_rate", "0")) != Decimal(1)
                else "El valor del tipo de cambio es incorrecto para la moneda, ")
            error = (f"{error}{msjError}")
        elif Decimal(row.get("exchange_rate", "0")) != 1:
            new_row["exchange_rate"] = "1"
            row["exchange_rate"] = "1"

        return row, new_row, error

    def validations_for_details(self, row, new_row, error):
        if row.get("related_invoice"):
            row, new_row, msjError = self.getRelatedInvoice(row, new_row)
            error = (f"{error}{msjError}")
        if row.get("contract_short_name") and row.get("customer_id"):
            row, new_row, msjError = self.getContracts(row, new_row)
            error = (f"{error}{msjError}")
        if row.get("amount_retained") and row.get("amount_retained") != "0":
            row, new_row, msjError = self.getRetained(row, new_row)
            error = (f"{error}{msjError}")
        if len(row.get("observations", "")) > 250:
            error = f"{error}La observacion de factura supera 250 caracteres, "

        return row, new_row, error

    @staticmethod
    def transform_result(results):
        result_list = [
            replace_to_str({column: getattr(result, column) for column in result._fields})
            for result in results
        ]

        return next(iter(result_list), None)

    @staticmethod
    def is_valid_variable(value):
        if value is None:
            return False
        if isinstance(value, (str, list, dict)):
            if isinstance(value, str):
                return value.strip().lower() not in ("", "none", "null")
            return len(value) > 0
        return True

    def getContracts(self, row, new_row):
        contract_repository = ContractRepository(session_manager=self.session_manager)
        amount_to_bill = new_row.get("subTotal")
        releasable_amount = 0
        if (row.get("customer_integration_id", "")):
            filter_contract = FilterContract(customer_integration_id=row.get("customer_integration_id"),short_name=row.get("contract_short_name"))
        else:
            filter_contract = FilterContract(customer_id=row.get("customer_id"),short_name=row.get("contract_short_name"))
        contract_id = contract_repository.search_contract_for_batch(filter_contract)
        val = ""
        if contract_id:
            contract = {}
            related_document = new_row.get("related_cfdis", [])[0].get("related_document_id", None) if new_row.get("related_cfdis", []) else None
            if related_document and int(row.get("tiporelacion_sat", 0)) == 4:
                contract_repository = ContractRepository(self.session_manager)
                releasable_amount = contract_repository.get_releasable_subtotal_contract_by_id([related_document], contract_id)
            row["contract_id"] = contract_id
            contract["contract_invoice_id"] = str(uuid7())
            contract["invoice_id"] = new_row.get("invoice_id")
            contract["contract_id"] = contract_id
            contract["amount_to_bill"] = amount_to_bill
            contract["percentage"] = "100"
            contract["total_amount"] = new_row.get("total")
            contract["object_status_id"] = Generico.ACTIVO.value
            available_to_bill, failed_contract_name = (
                validate_balance_contract(
                    contract_id, amount_to_bill, self.session_manager, releasable_amount
                )
            )
            if available_to_bill:
                new_row["contracts"].append(contract)
            else:
                logger.info(f"request_id: {self.request_id} - Contrato ({failed_contract_name}) sin saldo suficiente")
                val = " (contrato sin saldo), "
        else:
            logger.info(f"request_id: {self.request_id} - response: No se encontró contrato")
            val = " (No se encontró contrato), "

        return row, new_row, val

    @staticmethod
    def getRetained(row, new_row):
        error = ""
        retained = new_row.get("amount_retained")
        try:
            retained_decimal = Decimal(str(retained))
            if retained_decimal > 0 and retained_decimal <= 100:
                new_row.setdefault("import_retained", {})
                new_row["import_retained"]["amount_retained"] = str(retained_decimal)
                new_row["import_retained"]["type_retained"] = "PORCENTAJE"
            else:
                error = "TASA_RETENCION no es válido, "
        except (InvalidOperation, TypeError, ValueError):
            error = "TASA_RETENCION no es válido, "

        return row, new_row, error

    def getRelatedInvoice(self, row, new_row):
        error = ""
        postmark_repository = ElectronicPostmarkRepository(session_manager=self.session_manager)
        cat_repository = CatalogsRepository(session_manager=self.session_manager)
        related_data = postmark_repository.get_customer_from_electronic_postmark(row.get("related_invoice"), CatDocumentTypes.FACTURA.value)
        if related_data and row.get("customer_id") and str(related_data.customer_id) == str(row.get("customer_id")):
            tiporelacion_data = cat_repository.get_tiporelacion_by_tiporelacion_sat(
                row.get("tiporelacion_sat")
            )
            if tiporelacion_data and int(row.get("tiporelacion_sat")) != 1:
                new_relation = {}
                new_relation["cfdi_relationship_id"] = str(uuid7())
                new_relation["cat_tiporelacion_sat_id"] = str(tiporelacion_data.cat_tiporelacion_sat_id)
                new_relation["clave_tipo_relacion_sat"] = row.get("tiporelacion_sat")
                new_relation["uuid_postmark_related"] = row.get("related_invoice")
                new_relation["related_document_id"] = related_data.cfdi_id
                new_relation["cat_document_type_id"] = CatDocumentTypes.FACTURA.value
                new_relation["is_cancellation"] = int(row.get("tiporelacion_sat")) != 7
                new_row["related_cfdis"].append(new_relation)
            else:
                error = "El Tipo de relación de factura no existe, "
        else:
            error = "Cliente de factura a relacionar no es el mismo cliente a facturar, "

        return row, new_row, error

    @staticmethod
    def truncate(value, n):
        '''Truncates/pads a Decimal value to n decimal places without rounding'''
        if not isinstance(value, Decimal):
            value = Decimal(str(value)) 
        quantize_str = '1.' + '0' * n 
        return value.quantize(Decimal(quantize_str), rounding=ROUND_DOWN)
