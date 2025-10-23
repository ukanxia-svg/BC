from sqlalchemy import MetaData, func
from sqlmodel import or_, select, update, delete, and_
from datetime import datetime
from typing import List, Dict, Any, Tuple, Optional
import logging

from domain.utils.constants import SCHEMA_BILLING, CatObject
from domain.entities.catalogs.cat_object import CatObjects
from domain.entities.payments.payment_record import PaymentRecord
from domain.entities.payments.payment_record_invoice import PaymentRecordInvoice
from domain.entities.invoice.invoices import Invoices
from domain.entities.invoice.invoice_fix_data import InvoiceFixData
from domain.entities.customers.customers import Customers
from domain.entities.companies.company import Company
from domain.entities.companies.subsidiary import Subsidiaries
from domain.entities.catalogs.cat_moneda_sat import CatMonedaSat
from domain.entities.catalogs.cat_formapago_sat import CatFormaPagoSat
from domain.entities.catalogs.cat_taxes import CatTaxes
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.cat_status import CatStatus

logger = logging.getLogger(__name__)


class PaymentRecordRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager
        self.metadata = MetaData()

    def find(self, payment_record_id: str):
        try:
            query = select(PaymentRecord).where(PaymentRecord.payment_record_id == payment_record_id)
            result = self.session_manager.session.execute(query).scalars().first()
            return result
        except Exception as e:
            self.session_manager.session.rollback()
            raise e
        
    def create(self, data: dict):
        try:
            payment_record = PaymentRecord(**data)
            self.session_manager.session.add(payment_record)
            self.session_manager.session.flush()
            return payment_record
        except Exception as e:
            self.session_manager.session.rollback()
            raise e
    
    def update(self, payment_record_id: str, data: dict):
        # Obtener el nombre del estado desde el data recibido
        status_name = data.get('object_status_id')
        
        if status_name is None:
            raise ValueError("Missing required field: 'object_status_id' in data")
        
        object_name = CatObject.PAYMENT_RECORDS.value

        # Buscar el UUID correcto del estado
        status_lookup_query = (
            select(ObjectStatus.object_status_id)
            .join(CatObjects, CatObjects.cat_object_id == ObjectStatus.cat_object_id)
            .join(CatStatus, CatStatus.cat_status_id == ObjectStatus.cat_status_id)
            .where(
                CatObjects.name == object_name,
                CatStatus.name == status_name
            )
        )

        result = self.session_manager.session.execute(status_lookup_query).scalar_one_or_none()

        if result is None:
            raise ValueError(f"No se encontró object_status_id para {object_name} con estado '{status_name}'")

        data['object_status_id'] = result
                
        try:
            query = (
                update(PaymentRecord)
                .where(PaymentRecord.payment_record_id == payment_record_id)
                .values(**data)
            )
            result = self.session_manager.session.execute(query)
            self.session_manager.session.flush()
                
            return result
        except Exception as e:
            self.session_manager.session.rollback()
            raise e

    def delete(self, payment_record_id: str):
        try:
            query = delete(PaymentRecord).where(PaymentRecord.payment_record_id == payment_record_id)
            payment_record = self.session_manager.session.exec(query)
            self.session_manager.session.commit()
            return payment_record
        except Exception as e:
            self.session_manager.session.rollback()
            raise e

    def list_payment_records_without_proof_retention_older_than(self, cutoff_datetime: datetime):
        try:
            query = (
                select(
                    PaymentRecord.payment_record_id,
                    PaymentRecord.customer_id,
                    PaymentRecord.bank_account,
                    PaymentRecord.reference_bankfeed,
                    PaymentRecord.total_amount,
                    PaymentRecord.created_at,
                    Customers.name.label('customer_name'),
                    Customers.short_name.label('customer_short_name'),
                    Company.name.label('company_name')
                )
                .select_from(PaymentRecord)
                .join(Customers, PaymentRecord.customer_id == Customers.customer_id)
                .join(Company, PaymentRecord.company_id == Company.company_id)
                .where(
                    and_(
                        or_(
                            PaymentRecord.proof_retention == False,
                            PaymentRecord.proof_retention.is_(None)
                        ),
                        PaymentRecord.created_at < cutoff_datetime
                    )
                )
            )
        
            results = self.session_manager.session.execute(query).all()
            
            payment_records = [
                {
                    'payment_record_id': str(row.payment_record_id),
                    'customer_id': str(row.customer_id),
                    'bank_account': row.bank_account,
                    'reference_bankfeed': row.reference_bankfeed,
                    'total_amount': str(row.total_amount),
                    'created_at': row.created_at.isoformat() if row.created_at else None,
                    'customer_name': row.customer_name,
                    'customer_short_name': row.customer_short_name,
                    'company_name': row.company_name,
                }
                for row in results
            ]

            return payment_records

        except Exception as e:
            self.session_manager.session.rollback()
            raise e

    def fetch_invoices_for_payment_records(self, payment_record_ids: list) -> dict:
        """Fetch all invoices related to the given payment record IDs."""
        try:
            query = (
                select(
                    PaymentRecordInvoice.payment_record_id,
                    PaymentRecordInvoice.invoice_id,
                    PaymentRecordInvoice.amount_total,
                    InvoiceFixData.formatted_folio
                )
                .join(Invoices, PaymentRecordInvoice.invoice_id == Invoices.invoice_id)
                .join(InvoiceFixData, Invoices.invoice_id == InvoiceFixData.invoice_id)
                .where(PaymentRecordInvoice.payment_record_id.in_(payment_record_ids))
            )
            
            results = self.session_manager.session.exec(query).all()
            
            invoices_by_payment_record = {}
            
            for row in results:
                payment_record_id = str(row.payment_record_id)
                if payment_record_id not in invoices_by_payment_record:
                    invoices_by_payment_record[payment_record_id] = []
                
                invoices_by_payment_record[payment_record_id].append({
                    'invoice_id': str(row.invoice_id),
                    'amount_total': float(row.amount_total) if row.amount_total else 0.0,
                    'formatted_folio': row.formatted_folio
                })
            
            return invoices_by_payment_record

        except Exception as e:
            self.session_manager.session.rollback()
            raise e

    def list_payment_records_by_customer_id(self, customer_id: str, limit: int = None) -> List[Dict[str, Any]]:
        """
        Lista todos los payment records de un customer específico
        """
        try:
            query = select(PaymentRecord).where(PaymentRecord.customer_id == customer_id)
            
            if limit:
                query = query.limit(limit)
            
            results = self.session_manager.session.execute(query).scalars().all()
            
            # Convertir a diccionarios
            items = []
            for record in results:
                item = {
                    "payment_record_id": str(record.payment_record_id),
                    "date_payment_record": record.date_payment_record.isoformat() if record.date_payment_record else None,
                    "customer_id": str(record.customer_id),
                    "customer_short_name": record.customer_short_name,
                    "name": record.name,
                    "company_id": str(record.company_id) if record.company_id else None,
                    "company_name": record.company_name,
                    "subsidiary_id": str(record.subsidiary_id) if record.subsidiary_id else None,
                    "subsidiary_name": record.subsidiary_name,
                    "cat_moneda_sat_id": str(record.cat_moneda_sat_id) if record.cat_moneda_sat_id else None,
                    "moneda": record.moneda,
                    "total_amount": record.total_amount,
                    "subtotal_amount": record.subtotal_amount,
                    "cat_tax_id": str(record.cat_tax_id) if record.cat_tax_id else None,
                    "iva_tax_percentage": record.iva_tax_percentage,
                    "tax_amount": record.tax_amount,
                    "financial_expense": record.financial_expense,
                    "retention": record.retention,
                    "reference_bankfeed": record.reference_bankfeed,
                    "bank_account": record.bank_account,
                    "object_status_id": str(record.object_status_id) if record.object_status_id else None,
                    "invoice_status": record.invoice_status,
                    "cat_formapago_sat_id": str(record.cat_formapago_sat_id) if record.cat_formapago_sat_id else None,
                    "formapago_sat": record.formapago_sat,
                    "proof_payment": record.proof_payment,
                    "proof_payment_archive": record.proof_payment_archive,
                    "proof_payment_date": record.proof_payment_date.isoformat() if record.proof_payment_date else None,
                    "proof_retention": record.proof_retention,
                    "proof_retention_archive": record.proof_retention_archive,
                    "proof_retention_date": record.proof_retention_date.isoformat() if record.proof_retention_date else None,
                    "proof_extra": record.proof_extra,
                    "proof_extra_archive": record.proof_extra_archive,
                    "proof_extra_date": record.proof_extra_date.isoformat() if record.proof_extra_date else None,
                    "user_id": str(record.user_id) if record.user_id else None,
                    "reason_rejection": record.reason_rejection,
                    "process_date": record.process_date.isoformat() if record.process_date else None,
                }
                items.append(item)
            
            return items
            
        except Exception as e:
            logger.error(f"Error listing payment records for customer {customer_id}: {e}")
            raise e

    def paginate(self, customer_id: str, page: int = 1, max_rows: int = 10, 
                 prioritize: str = "latest") -> Tuple[List[Dict[str, Any]], int, Optional[Dict[str, Any]]]:
        """
        Pagina los payment records de un customer
        
        Args:
            customer_id: ID del customer
            page: Número de página (empieza en 1)
            max_rows: Cantidad de registros por página
            prioritize: Criterio de ordenamiento ("latest" para más recientes primero)
        
        Returns:
            Tuple con (items_paginados, total_count, next_cursor)
        """
        try:
            count_query = select(func.count()).select_from(PaymentRecord).where(
                and_(
                    PaymentRecord.customer_id == customer_id,
                    # TODO: Agregar status para mostrar
                )
            )
            total_count = self.session_manager.session.execute(count_query).scalar()
            
            # Query principal con todos los joins necesarios
            query = (
                select(
                    PaymentRecord.payment_record_id,
                    PaymentRecord.date_payment_record,
                    PaymentRecord.customer_id,
                    Customers.name.label('customer_name'),
                    Customers.short_name.label('customer_short_name'),
                    PaymentRecord.cat_formapago_sat_id,
                    CatFormaPagoSat.formapago_sat,
                    PaymentRecord.cat_moneda_sat_id,
                    CatMonedaSat.short_name.label('moneda'),
                    PaymentRecord.subtotal_amount,
                    PaymentRecord.cat_tax_id,
                    CatTaxes.tax_percentage.label('iva_tax_percentage'),
                    PaymentRecord.tax_amount,
                    PaymentRecord.total_amount,
                    PaymentRecord.financial_expense,
                    PaymentRecord.retention,
                    PaymentRecord.object_status_id,
                    CatStatus.name.label('status_name'),
                    PaymentRecord.reference_bankfeed,
                    PaymentRecord.bank_account,
                    PaymentRecord.company_id,
                    Company.name.label('company_name'),
                    PaymentRecord.subsidiary_id,
                    Subsidiaries.name.label('subsidiary_name'),
                    PaymentRecord.proof_payment,
                    PaymentRecord.proof_payment_archive,
                    PaymentRecord.proof_payment_date,
                    PaymentRecord.proof_retention,
                    PaymentRecord.proof_retention_archive,
                    PaymentRecord.proof_retention_date,
                    PaymentRecord.proof_extra,
                    PaymentRecord.proof_extra_archive,
                    PaymentRecord.proof_extra_date,
                    PaymentRecord.user_id,
                    PaymentRecord.reason_rejection,
                    PaymentRecord.process_date
                )
                .select_from(PaymentRecord)
                .join(Customers, PaymentRecord.customer_id == Customers.customer_id)
                .join(Company, PaymentRecord.company_id == Company.company_id)
                .outerjoin(Subsidiaries, PaymentRecord.subsidiary_id == Subsidiaries.subsidiary_id)
                .outerjoin(CatMonedaSat, PaymentRecord.cat_moneda_sat_id == CatMonedaSat.cat_moneda_sat_id)
                .outerjoin(CatFormaPagoSat, PaymentRecord.cat_formapago_sat_id == CatFormaPagoSat.cat_formapago_sat_id)
                .outerjoin(CatTaxes, PaymentRecord.cat_tax_id == CatTaxes.cat_tax_id)
                .outerjoin(ObjectStatus, PaymentRecord.object_status_id == ObjectStatus.object_status_id)
                .outerjoin(CatStatus, ObjectStatus.cat_status_id == CatStatus.cat_status_id)
                .where(PaymentRecord.customer_id == customer_id)
                .order_by(PaymentRecord.date_payment_record.desc() if prioritize == "latest" else PaymentRecord.date_payment_record.asc())
                .offset((page - 1) * max_rows)
                .limit(max_rows)
            )
            
            results = self.session_manager.session.execute(query).all()
            
            if not results:
                return [], total_count, None
            
            payment_record_ids = [str(row.payment_record_id) for row in results]
            invoices_query = (
                select(
                    PaymentRecordInvoice.payment_record_id,
                    InvoiceFixData.formatted_folio,
                    PaymentRecordInvoice.exchange_rate
                )
                .select_from(PaymentRecordInvoice)
                .join(Invoices, PaymentRecordInvoice.invoice_id == Invoices.invoice_id)
                .join(InvoiceFixData, Invoices.invoice_id == InvoiceFixData.invoice_id)
                .where(PaymentRecordInvoice.payment_record_id.in_(payment_record_ids))
            )
            
            invoices_results = self.session_manager.session.execute(invoices_query).all()
            
            invoices_map = {}
            exchange_rate_map = {}

            for inv_row in invoices_results:
                pr_id = str(inv_row.payment_record_id)
                if pr_id not in invoices_map:
                    invoices_map[pr_id] = []
                invoices_map[pr_id].append(inv_row.formatted_folio)
                
                if pr_id not in exchange_rate_map and inv_row.exchange_rate:
                    exchange_rate_map[pr_id] = inv_row.exchange_rate
            
            items = []
            for row in results:
                pr_id = str(row.payment_record_id)
                formatted_folios = invoices_map.get(pr_id, [])
                exchange_rate = exchange_rate_map.get(pr_id)
                total_neto = (row.total_amount or 0) + (row.financial_expense or 0) - (row.retention or 0)
                
                items.append({
                    "payment_record_id": pr_id,
                    "date_payment_record": row.date_payment_record.isoformat() if row.date_payment_record else None,
                    "customer_id": str(row.customer_id),
                    "customer_short_name": row.customer_short_name,
                    "customer_name": row.customer_name,
                    "formapago_sat": row.formapago_sat,
                    "formatted_folios": ", ".join(formatted_folios) if formatted_folios else "",
                    "moneda": row.moneda,
                    "subtotal_amount": row.subtotal_amount,
                    "iva_tax_percentage": row.iva_tax_percentage,
                    "tax_amount": row.tax_amount,
                    "total_amount": row.total_amount,
                    "financial_expense": row.financial_expense,
                    "retention": row.retention,
                    "total_neto": total_neto,
                    "exchange_rate": float(exchange_rate) if exchange_rate else None,
                    "invoice_status": row.status_name,
                    "reference_bankfeed": row.reference_bankfeed,
                    "bank_account": row.bank_account,
                    "company_id": str(row.company_id) if row.company_id else None,
                    "company_name": row.company_name,
                    "subsidiary_id": str(row.subsidiary_id) if row.subsidiary_id else None,
                    "subsidiary_name": row.subsidiary_name,
                    "cat_moneda_sat_id": str(row.cat_moneda_sat_id) if row.cat_moneda_sat_id else None,
                    "cat_tax_id": str(row.cat_tax_id) if row.cat_tax_id else None,
                    "object_status_id": str(row.object_status_id) if row.object_status_id else None,
                    "cat_formapago_sat_id": str(row.cat_formapago_sat_id) if row.cat_formapago_sat_id else None,
                    "proof_payment": row.proof_payment,
                    "proof_payment_archive": row.proof_payment_archive,
                    "proof_payment_date": row.proof_payment_date.isoformat() if row.proof_payment_date else None,
                    "proof_retention": row.proof_retention,
                    "proof_retention_archive": row.proof_retention_archive,
                    "proof_retention_date": row.proof_retention_date.isoformat() if row.proof_retention_date else None,
                    "proof_extra": row.proof_extra,
                    "proof_extra_archive": row.proof_extra_archive,
                    "proof_extra_date": row.proof_extra_date.isoformat() if row.proof_extra_date else None,
                    "user_id": str(row.user_id) if row.user_id else None,
                    "reason_rejection": row.reason_rejection,
                    "process_date": row.process_date.isoformat() if row.process_date else None,
                })
            
            next_cursor = {"page": page + 1} if ((page - 1) * max_rows + max_rows) < total_count else None
            
            return items, total_count, next_cursor
            
        except Exception as e:
            logger.error(f"Error paginating payment records for customer {customer_id}: {e}")
            return [], 0, None

    def list_payment_records(self, filters={}):
        """
        Lista todos los payment records con filtros opcionales
        """
        try:
            query = (
                select(
                    PaymentRecord.payment_record_id,
                    PaymentRecord.customer_id,
                    PaymentRecord.bank_account,
                    PaymentRecord.reference_bankfeed,
                    PaymentRecord.total_amount,
                    PaymentRecord.created_at,
                    Customers.name.label('customer_name'),
                    Customers.short_name.label('customer_short_name'),
                    Company.name.label('company_name')
                )
                .join(Customers, PaymentRecord.customer_id == Customers.customer_id)
                .join(Company, PaymentRecord.company_id == Company.company_id)
            )
            
            # Agregar condicional para filtro opcional de customer_id
            customer_id = filters.get('customer_id')
            if customer_id:
                query = query.where(PaymentRecord.customer_id == customer_id)

            results = self.session_manager.session.exec(query).all()
            
            return results
            
        except Exception as e:
            logger.error(f"Error listing payment records with filters {filters}: {e}")
            raise e
        