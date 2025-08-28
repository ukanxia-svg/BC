from decimal import ROUND_HALF_UP, Decimal
import logging
from copy import deepcopy
from result import Err, Ok
from uuid_extensions import uuid7
from application.actions.custom_action import register_action
from application.actions.notifications.notificactions import get_struct_config_notification, send_notification
from application.events_manager import DOMAIN_EVENTS
from domain.entities.filter import FilterPromissoryNote
from domain.entities.promissory_note.invoice_promissory_note import (
    InvoicePromissoryNote,
)
from domain.repositories.invoice.invoice_repository import InvoiceBalanceRepository
from domain.repositories.catalogs.cat_tax_repository import CatTaxesRepository
from domain.repositories.promissory_note.promissorynotes_repository import (
    InvoicePromissoryNoteRepository,
    PromissoryNoteRepository,
    build_promissory_note_html
)
from domain.utils.constants import NOTIFICATION_PROMISSORY, NOTIFICATION_PROMISSORY_CREATE, NOTIFICATION_PROMISSORY_DELETE, NOTIFICATION_PROMISSORY_UPDATE, TZ
from datetime import datetime
from domain.utils.replace_to_str import replace_to_str
from infrastructure.session_manager import SessionManager
import pendulum
from domain.utils.status_enums import PromissoryNote
from domain.utils.response_message import ErrorMessage, OkMessage

logger = logging.getLogger(__name__)

@register_action("billing-collect.promissory-notes.search.in")
def promissory_note_list(data, context):
    try:
        with SessionManager() as session_manager:
            filter_promissory_note = FilterPromissoryNote(**data)

            promissory_note = PromissoryNoteRepository(
                session_manager
            ).promissory_note_list(filter_promissory_note)

            return Ok(promissory_note)

    except Exception as e:
        logger.error(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")
        return Err(ErrorMessage.UNEXPECTED_ERROR.value)


@register_action("billing-collect.promissory-notes-invoice.search.in")
def promissory_note_invoice(data, context):
    try:
        with SessionManager() as session_manager:
            filter_promissory_note = FilterPromissoryNote(**data)

            promissory_note = PromissoryNoteRepository(
                session_manager
            ).promissory_note_invoice(filter_promissory_note)

            logger.info(f"promissory_note_invoice: {promissory_note}")

            if not promissory_note:
                return Err(ErrorMessage.PROMISSORY_NOTE_LIST.value)

            return Ok(promissory_note)
    except Exception as e:
        logger.error(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")
        return Err(ErrorMessage.UNEXPECTED_ERROR.value)


@register_action("billing-collect.promissory-notes-related.search.in")
def promissory_note_related(data, context):
    try:
        with SessionManager() as session_manager:
            filter_promissory_note = FilterPromissoryNote(**data)

            promissory_note = PromissoryNoteRepository(
                session_manager
            ).promissory_note_related(filter_promissory_note)

            if not promissory_note:
                return Err(ErrorMessage.PROMISSORY_NOTE_LIST.value)

            return Ok(promissory_note)
    except Exception as e:
        logger.error(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")
        return Err(ErrorMessage.UNEXPECTED_ERROR.value)


@register_action("billing-collect.invoice-promissory-note.create.in")
def invoice_promissory_note_add(data, context):
    try:
        with SessionManager() as session_manager:
            result = process_invoice_promissory_note(data, session_manager, context)
            if isinstance(result, Err):
                return result

            try:
                domain_events = []
                data_promissory_note = InvoicePromissoryNoteRepository(
                    session_manager.session
                ).get_promissory_note_id(data["promissory_note_id"])

                data_promissory_note = {
                    "promissory_note_id": data_promissory_note.promissory_note_id,
                    "object_status_id": data_promissory_note.object_status_id,
                }

                data_invoice_promissory_note = InvoicePromissoryNoteRepository(
                    session_manager
                ).get_invoice_promissory_note_once(
                    data["invoice_id"], data["promissory_note_id"]
                )

                data_domain = {
                    "promissory_notes": [replace_to_str(data_promissory_note)],
                    "relationship": [
                        replace_to_str(item.model_dump())
                        for item in [data_invoice_promissory_note]
                    ],
                }
                
                domain_events.append({
                    "event": "billing-collect.invoice-promissory-note.created.out",
                    "data": data_domain
                })
                
                # Obtiene la configuración de notificaciones estructuradas según el evento y la sesión actual
                notifications = get_struct_config_notification(
                    context["event"], session_manager.session
                )
                
                # Extrae los IDs de pagarés asociados desde la clave "relationship" del dominio de datos
                invoice_promissory_notes_ids = list({
                    item.get("invoice_promissory_note_id")          # Obtiene el ID del pagaré si existe
                    for item in data_domain.get("relationship", []) # Itera sobre la lista de relaciones, o una lista vacía si no existe
                    if item.get("invoice_promissory_note_id")       # Filtra solo los elementos que tienen un ID válido
                })
                
                # Verifica si hay notificaciones configuradas
                if len(notifications) > 0:
                    logger.info(notifications)
                    
                    # Evita notificaciones duplicadas por name
                    seen_notification_names = set()
                    
                    # Recorre cada notificación configurada
                    for item_notification in notifications:
                        name = item_notification.get("name") 
                            
                        if name == NOTIFICATION_PROMISSORY_CREATE and name not in seen_notification_names:
                            seen_notification_names.add(name)
                            
                            logger.info(f"----- Inicia Notificación -----: {invoice_promissory_notes_ids}") 
                            
                            # Ejecuta el proceso de notificación para pagarés
                            invoice_promissory_notification = invoice_promissory_note_notification(
                                invoice_promissory_notes_ids,  # Lista de pagarés asociados
                                item_notification,             # Configuración específica de la notificación
                                session_manager.session,       # Sesión de base de datos
                                context["event"],              # Evento actual que disparó la lógica
                            )
                            
                            logger.info(f" ----- fin de Notificación -----{len(invoice_promissory_notification)} para el evento: {context['event']}") 
                            
                            domain_events.extend(invoice_promissory_notification)
                            
                DOMAIN_EVENTS[context["event"]] = domain_events

                return Ok(OkMessage.SUCCESSFUL_OPERATION.value)

            except Exception as e:
                logger.error(f"invoice_promissory_note_add: {e}")
                return Err(ErrorMessage.UNEXPECTED_ERROR.value)

    except Exception as e:
        logger.error(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")
        return Err(ErrorMessage.UNEXPECTED_ERROR.value)


def process_invoice_promissory_note(data, session_manager, context):
    try:
        invoice_promissory_note = InvoicePromissoryNote(**data)
        usuario = context["email"]
        promissory_note_repository = PromissoryNoteRepository(session_manager)
        cat_tax_repository = CatTaxesRepository(None, session_manager)

        date_str = data["invoice_promissory_note_date"]
        date_related_promissory_notes = datetime.strptime(date_str, "%d/%m/%Y")

        data_tax_number = cat_tax_repository.get_tax_number(data["cat_tax_id"])
        related_tax_amount = float(data["related_amount"]) * data_tax_number.tax_number

        existing_promissory_note = (
            promissory_note_repository.promissory_get_by_invoice_promissory(
                data["invoice_id"], data["promissory_note_id"]
            )
        )

        total_related_amount_promissory_notes = (
            promissory_note_repository.total_related_amount_promissory_notes(
                data["promissory_note_id"]
            )
        )

        for result in total_related_amount_promissory_notes:
            applied_amount = (
                round(Decimal(result.total_amount_promisory_note),2)
                if result.total_amount_promisory_note
                else round(Decimal(0),2)
            )

            amount = round(Decimal(result.amount),2) if result.amount else round(Decimal(0), 2)
            applied_final_amount = round(applied_amount + Decimal(data["related_amount"]), 2)
            if applied_final_amount <= amount:
                validate_amount_to_relate(
                    session_manager, promissory_note_repository, data
                )
            else:
                logger.error(f"{ErrorMessage.AMOUNT_TO_RELATE_EXCEED.value}")
                return Err(ErrorMessage.AMOUNT_TO_RELATE_EXCEED.value)

        availability_invoice_promissory = (
            promissory_note_repository.availability_invoice_promissory(
                data["invoice_id"], data["related_amount"]
            )
        )

        if not availability_invoice_promissory:
            return Err(ErrorMessage.AMOUNT_TO_RELATE_EXCEED.value)

        if existing_promissory_note:
            updated_data = {
                "related_tax_amount": related_tax_amount,
                "related_amount": data["related_amount"],
                "updated_by": usuario,
                "updated_at": pendulum.now(tz=TZ),
            }
            if not promissory_note_repository.invoice_promissory_note_update(
                existing_promissory_note, updated_data
            ):
                return Err(ErrorMessage.UNEXPECTED_ERROR.value)
        else:
            invoice_promissory_note.related_tax_amount = related_tax_amount
            invoice_promissory_note.invoice_promissory_note_date = (
                date_related_promissory_notes
            )
            invoice_promissory_note.invoice_promissory_note_user = usuario
            invoice_promissory_note.created_by = usuario
            invoice_promissory_note.created_at = pendulum.now(tz=TZ)
            invoice_promissory_note.updated_by = usuario
            invoice_promissory_note.updated_at = pendulum.now(tz=TZ)
            promissory_note_repository.promissory_note_add(invoice_promissory_note)

        if not update_status_promissory_notes(
            session_manager,
            promissory_note_repository,
            invoice_promissory_note.promissory_note_id,
        ):
            logger.error(f"{ErrorMessage.UNEXPECTED_ERROR.value}")
            return Err(ErrorMessage.UNEXPECTED_ERROR.value)

    except Exception as e:
        logger.error(f"{ErrorMessage.UNEXPECTED_ERROR.value}: {e}")
        return Err(ErrorMessage.UNEXPECTED_ERROR.value)

def selected_promisory_note_delete(data, context, session_manager):
    try:
        domain_events = []
        invoice_promissory_notes = data["invoice_promissory_notes"]
        promissory_note_id = invoice_promissory_notes[0]["promissory_note_id"]

        promissory_note_repository = PromissoryNoteRepository(session_manager)
        invoice_promissory_note_repository = InvoicePromissoryNoteRepository(session_manager)

        data_domain_invoice_promissory_note = []

        total_returned_amount = Decimal(0)
        
        # Crea una lista con los IDs de pagarés asociados, 
        # filtrando aquellos elementos que tengan un ID válido.
        invoice_promissory_notes_ids = [
            item["promissory_note_id"]
            for item in invoice_promissory_notes
            if item.get("promissory_note_id")
        ]
        
        # Crea una lista con los IDs de invoice_id
        invoice_ids = [
            item.get("invoice_id")
            for item in (invoice_promissory_notes or [])
            if item.get("invoice_id")
        ]

        for id_invoice in invoice_ids:
            if invoice_ids: 
                # Obtiene la configuración de notificaciones estructuradas según el evento y la sesión actual
                notifications = get_struct_config_notification(context["event"], session_manager.session)

                # Verifica si hay notificaciones configuradas o invoice_promissory_notes_ids
                if len(notifications) > 0 and len(invoice_promissory_notes_ids) > 0:
                    logger.info(notifications)
                    
                    # Evita notificaciones duplicadas por name
                    seen_notification_names = set()
                    for item_notification in notifications:
                        name = item_notification.get("name")
                        if name == NOTIFICATION_PROMISSORY_DELETE and name not in seen_notification_names:
                            seen_notification_names.add(name)
                            
                            logger.info(f"----- Inicia Notificación -----: {invoice_promissory_notes_ids}") 
                            # Ejecuta el proceso de notificación para pagarés
                            invoice_promissory_notification = invoice_promissory_note_notification(
                                invoice_promissory_notes_ids,  # Lista de pagarés asociados
                                item_notification,             # Configuración específica de la notificación
                                session_manager.session,       # Sesión de base de datos
                                context["event"],              # Evento actual que disparó la lógica
                                id_invoice                    # Lista de invoice_ids asociados
                            )
                            
                            logger.info(f" ----- fin de Notificación -----{len(invoice_promissory_notification)} para el evento: {context['event']}") 
                            domain_events.extend(invoice_promissory_notification)

        for invoice in invoice_promissory_notes:
            invoice_id = invoice["invoice_id"]
            existing_promissory_note = invoice_promissory_note_repository.get_invoice_promissory_note_once(
                invoice_id, promissory_note_id
            )

            if existing_promissory_note:
                total_returned_amount += existing_promissory_note.related_amount

                promissory_note_repository.promissory_note_delete(existing_promissory_note)
                data_domain_invoice_promissory_note.append(replace_to_str(existing_promissory_note.model_dump()))

        if not data_domain_invoice_promissory_note:
            return Err(ErrorMessage.PROMISSORY_NOTE_LIST.value)

        related_amount = promissory_note_repository.get_balance(
            promissory_note_id, "promissory_note"
        )
        if related_amount:
            promissory_note_details, balance = related_amount
            if balance is not None:
                promissory_note_details.updated_by = context["email"]
                promissory_note_details.updated_at = pendulum.now(tz=TZ)

            if balance is None or promissory_note_details.amount == balance:
                promissory_note_details.object_status_id = PromissoryNote.PENDIENTE.value
            elif balance < promissory_note_details.amount and balance > 0:
                promissory_note_details.object_status_id = PromissoryNote.PARCIALMENTE.value
            elif balance == 0:
                promissory_note_details.object_status_id = PromissoryNote.TOTALMENTE.value

            promissory_note_repository.invoice_promissory_note_update(
                promissory_note_repository.get_promissory_note_by_id(
                    promissory_note_id
                ),
                promissory_note_details)

            data_promissory_note = InvoicePromissoryNoteRepository(session_manager.session).get_promissory_note_id(
                promissory_note_details.promissory_note_id
            )

            data_domain_promissory_note = {
                "promissory_note_id": data_promissory_note.promissory_note_id,
                "object_status_id": data_promissory_note.object_status_id,
            }
            
            data_domain = {
                "promissory_notes": [replace_to_str(data_domain_promissory_note)],
                "relationship": data_domain_invoice_promissory_note
            }

            domain_events.append({
                "event": "billing-collect.invoice-promissory-note.deleted.out",
                "data": data_domain
            })
            
            
            
            DOMAIN_EVENTS[context["event"]] = domain_events

    except Exception as e:
        logger.error(f"selected_promissory_note_delete: {e}")
        return Err(ErrorMessage.UNEXPECTED_ERROR.value)
    return Ok(OkMessage.SUCCESSFUL_OPERATION.value)

@register_action("billing-collect.invoice-promissory-note.delete.in")
def promisory_note_delete(data, context):
    try:
        with SessionManager() as session_manager:
            domain_events = []
            if data.get("invoice_promissory_notes", None):
                return selected_promisory_note_delete(data, context, session_manager)

            promissory_note_id = data["promissory_note_id"]

            promissory_note_repository = PromissoryNoteRepository(session_manager)
            promissory_notes = promissory_note_repository.promissory_notes_list(
                promissory_note_id
            )

            data_domain_invoice_promissory_note = [
                replace_to_str(item.model_dump()) for item in promissory_notes
            ]
            
            # Crea una lista con los IDs de pagarés asociados, 
            # filtrando aquellos elementos que tengan un ID válido.
            invoice_promissory_notes_ids = [
                item.invoice_promissory_note_id     # Obtiene el ID del pagaré
                for item in promissory_notes        # Itera sobre la lista de pagarés
                if item.invoice_promissory_note_id  # Filtra los que tengan un ID válido (no nulo)
            ]

            # Obtiene la configuración de notificaciones estructuradas según el evento y la sesión actual
            notifications = get_struct_config_notification(
                context["event"], session_manager.session
            )

            # Verifica si hay notificaciones configuradas o invoice_promissory_notes_ids
            if len(notifications) > 0 and len(invoice_promissory_notes_ids) > 0:
                logger.info(notifications)
                        
                # Evita notificaciones duplicadas por name
                seen_notification_names = set()
                
                # Recorre cada notificación configurada
                for item_notification in notifications:
                    name = item_notification.get("name") 
                    
                    if name == NOTIFICATION_PROMISSORY_DELETE and name not in seen_notification_names:
                        seen_notification_names.add(name)
                        
                        logger.info(f"----- Inicia Notificación -----: {invoice_promissory_notes_ids}") 
                        
                        invoice_promissory_notification = invoice_promissory_note_notification(
                            invoice_promissory_notes_ids,  # Lista de pagarés asociados
                            item_notification,             # Configuración específica de la notificación
                            session_manager.session,       # Sesión de base de datos
                            context["event"],              # Evento actual que disparó la lógica
                        )
                        
                        logger.info(f" ----- fin de Notificación -----{len(invoice_promissory_notification)} para el evento: {context['event']}") 
                        
                        domain_events.extend(invoice_promissory_notification)

            for promissory_note in promissory_notes:
                promissory_note_repository.promissory_note_delete(promissory_note)

            if promissory_note:
                related_amount = promissory_note_repository.get_balance(
                    promissory_note_id, "promissory_note"
                )
                if related_amount:
                    promissory_note_details, balance = related_amount
                    if balance == None:
                        promissory_note_details.object_status_id = (
                            PromissoryNote.PENDIENTE.value
                        )
                        promissory_note_repository.invoice_promissory_note_update

                        data_promissory_note = InvoicePromissoryNoteRepository(
                            session_manager.session
                        ).get_promissory_note_id(
                            promissory_note_details.promissory_note_id
                        )

                        data_domain_promissory_note = {
                            "promissory_note_id": data_promissory_note.promissory_note_id,
                            "object_status_id": data_promissory_note.object_status_id,
                        }

                        data_domain = {
                            "promissory_notes": [
                                replace_to_str(data_domain_promissory_note)
                            ],
                            "relationship": data_domain_invoice_promissory_note,
                        }
                        
                        domain_events.append({
                            "event": "billing-collect.invoice-promissory-note.deleted.out",
                            "data":data_domain
                        })
                        
                        DOMAIN_EVENTS[context["event"]] = domain_events
                        
                        return Ok(OkMessage.SUCCESSFUL_OPERATION.value)
            
            return Err(ErrorMessage.PROMISSORY_NOTE_LIST.value)

    except Exception as e:
        logger.error(f"promissory_note_delete: {e}")
        return Err(ErrorMessage.UNEXPECTED_ERROR.value)


@register_action("billing-collect.invoice-promissory-note.update.in")
def invoice_promissory_note_update(data, context):
    try:
        invoice_promissory_notes_ids= []
        domain_events = []
        with SessionManager() as session_manager:
            promissory_note_repository = PromissoryNoteRepository(session_manager)

            data["invoice_promissory_notes"].sort(key=lambda x: int(x["related_amount"]), reverse=False)

            valid, error_message = validate_amount_to_relate(
                    session_manager, promissory_note_repository, data
                )
            if not valid:
                return Err(error_message)
            
            for item_invoice_promissory_note in data.get('invoice_promissory_notes'):
                existing_promissory_note = (
                    promissory_note_repository.promissory_get_by_invoice_promissory(
                        item_invoice_promissory_note["invoice_id"], item_invoice_promissory_note["promissory_note_id"]
                    )
                )

                if not existing_promissory_note:
                    return Err(ErrorMessage.PROMISSORY_NOTE_NOT_FOUND.value)
                
                invoice_promissory_notes_ids.append(existing_promissory_note.invoice_promissory_note_id)

                cat_tax_repository = CatTaxesRepository(None, session_manager)                

                data_tax_number = cat_tax_repository.get_tax_number(item_invoice_promissory_note["cat_tax_id"])
                related_tax_amount = (
                    float(item_invoice_promissory_note["related_amount"]) * data_tax_number.tax_number
                )

                updated_data = {
                    "related_tax_amount": related_tax_amount,
                    "related_amount": item_invoice_promissory_note["related_amount"],
                    "updated_by": context["email"],
                    "updated_at": pendulum.now(tz=TZ),
                }

                if "related_amount" in updated_data:
                    existing_promissory_note.related_amount = round(Decimal(updated_data["related_amount"]),2)
                if "updated_by" in updated_data:
                    existing_promissory_note.updated_by = updated_data["updated_by"]
                if "updated_at" in updated_data:
                    existing_promissory_note.updated_at = updated_data["updated_at"]

                if not update_status_promissory_notes(
                session_manager,
                promissory_note_repository,
                item_invoice_promissory_note["promissory_note_id"],
                ):
                    logger.error(f"{ErrorMessage.UNEXPECTED_ERROR.value}")
                    return Err(ErrorMessage.UNEXPECTED_ERROR.value)     

            try:

                data_promissory_note = InvoicePromissoryNoteRepository(
                    session_manager.session
                ).get_promissory_note_id(data["invoice_promissory_notes"][0]["promissory_note_id"])

                data_promissory_note = {
                    "promissory_note_id": data_promissory_note.promissory_note_id,
                    "object_status_id": data_promissory_note.object_status_id,
                }

                data_invoice_promissory_note = InvoicePromissoryNoteRepository(
                    session_manager
                ).get_invoice_promissory_note_by_ids(
                    invoice_promissory_notes_ids
                )

                data_domain = {
                    "promissory_notes": [replace_to_str(data_promissory_note)],
                    "relationship": [replace_to_str(item.model_dump()) for item in data_invoice_promissory_note],
                }

                domain_events.append({
                    "event": "billing-collect.invoice-promissory-note.updated.out",
                    "data": data_domain
                })
                
                # Obtiene la configuración de notificaciones estructuradas según el evento y la sesión actual
                notifications = get_struct_config_notification(
                    context["event"], session_manager.session
                )
                
                # Crea una lista con los IDs de pagarés asociados, 
                # filtrando aquellos elementos que tengan un ID válido.
                invoice_promissory_notes_ids = list({
                    item.get("invoice_promissory_note_id")          # Obtiene el ID del pagaré
                    for item in data_domain.get("relationship", []) # Itera sobre la lista de pagarés
                    if item.get("invoice_promissory_note_id")       # Filtra los que tengan un ID válido (no nulo)
                })
                
                # Verifica si hay notificaciones configuradas o invoice_promissory_notes_ids
                if len(notifications) > 0:
                        logger.info(notifications)
                        
                        # Evita notificaciones duplicadas por name
                        seen_notification_names = set()
                        
                        # Recorre cada notificación configurada
                        for item_notification in notifications:
                            name = item_notification.get("name") 
                            
                            if name == NOTIFICATION_PROMISSORY_UPDATE and name not in seen_notification_names:
                                seen_notification_names.add(name)
                                
                                logger.info(f"----- Inicia Notificación -----: {invoice_promissory_notes_ids}") 
                                
                                # Ejecuta el proceso de notificación para pagarés
                                invoice_promissory_notification = invoice_promissory_note_notification(
                                    invoice_promissory_notes_ids, # Lista de pagarés asociados
                                    item_notification,            # Configuración específica de la notificación
                                    session_manager.session,      # Sesión de base de datos
                                    context["event"],             # Evento actual que disparó la lógica
                                )
                                
                                logger.info(f" ----- fin de Notificación -----{len(invoice_promissory_notification)} para el evento: {context['event']}") 
                                
                                domain_events.extend(invoice_promissory_notification)
                                
                DOMAIN_EVENTS[context["event"]] = domain_events                             

                return Ok(OkMessage.SUCCESSFUL_OPERATION.value)

            except Exception as e:
                logger.error(f"invoice_promissory_note_add: {e}")
                return Err(ErrorMessage.UNEXPECTED_ERROR.value)

    except Exception as e:
        logger.error(f"Unexpected error in invoice_promissory_note_update: {e}")
        return Err(ErrorMessage.UNEXPECTED_ERROR.value)


def update_status_promissory_notes(session_manager, repository, promissory_note_id):
    try:
        result = repository.get_balance(promissory_note_id, "promissory_note")
        if result:
            promissory_note_details, balance = result
            if balance is not None:
                balance = Decimal(balance)
                if balance == Decimal(promissory_note_details.amount):
                    promissory_note_details.object_status_id = (
                        PromissoryNote.PENDIENTE.value
                    )
                elif balance < Decimal(promissory_note_details.amount) and balance > 0:
                    promissory_note_details.object_status_id = (
                        PromissoryNote.PARCIALMENTE.value
                    )
                elif balance == 0:
                    promissory_note_details.object_status_id = (
                        PromissoryNote.TOTALMENTE.value
                    )
                return True
        return False
    except Exception as e:
        logger.error(f"{update_status_promissory_notes}: {e}")
        return False


def validate_amount_to_relate(session_manager, promissory_note_repository, data):
    '''
    Valida el saldo en los objetos de Facturas y Pagares
    '''
    try:
        invoice_promissory_note_repository = InvoicePromissoryNoteRepository(session_manager)
        invoice_balance_repository =  InvoiceBalanceRepository(session_manager.session)
        invoice_ids = list(set([item['invoice_id'] for item in data['invoice_promissory_notes']]))
        promissory_note_ids = set([item['promissory_note_id'] for item in data['invoice_promissory_notes']])

        logger.debug("# Invoice IDs:", invoice_ids)
        logger.debug("# Promissory Note IDs:", promissory_note_ids)
        promissory_note_id = next(iter(promissory_note_ids), None)
        promissory_note_data = promissory_note_repository.get_promissory_note_by_id(promissory_note_id)

        # Se obtiene la información de Pagare 
        if not promissory_note_data:
            logger.error(f'# Promissory_Note not Fount UUID: {promissory_note_id}')
            return False, ErrorMessage.PROMISSORY_NOTE_LIST.value
        
        amount_promissory_note = round(Decimal(promissory_note_data.amount),2)

        # Se obtiene el total de relaciones existentes por pagare y factura
        relationship_by_promissory_note = {}
        relationship_by_invoice = {}

        # Se obtienen los registros Aplicados al Pagare
        invoice_promissory_note_data = invoice_promissory_note_repository.get_invoice_promissory_note_by_promissory_note(promissory_note_id)

        for item_invoice_promissory in invoice_promissory_note_data:
            item_promissory_note_id = str(item_invoice_promissory.promissory_note_id)
            item_amount = Decimal(item_invoice_promissory.related_amount)
            
            relationship_by_promissory_note[item_promissory_note_id] = relationship_by_promissory_note.get(item_promissory_note_id, 0) + item_amount
            
        for invoice_id in invoice_ids:
            relationship_by_invoice[invoice_id] = invoice_promissory_note_repository.get_amount_related_invoice(invoice_id)


        # Agrupamos la nueva data por factura y por pagare
        new_amount_promissory_note = 0
        new_amount_invoice = {}

        for item_new in data.get('invoice_promissory_notes'):
            item_new_promissory_note_id = item_new['promissory_note_id']
            item_new_invoice_id = item_new['invoice_id']
            item_new_amount = Decimal(item_new['related_amount'])

            # Monto anterior que vamos a reemplazar
            monto_anterior = sum(
                Decimal(item.related_amount) for item in invoice_promissory_note_data
                if str(item.promissory_note_id) == item_new_promissory_note_id and str(item.invoice_id) == item_new_invoice_id
            )

            # Actualizamos los montos netos
            neto_amount_promissory_note = item_new_amount - monto_anterior
            new_amount_promissory_note += neto_amount_promissory_note
            new_amount_invoice[item_new_invoice_id] = new_amount_invoice.get(item_new_invoice_id, 0) + neto_amount_promissory_note

        # Verificamos el Saldo del Pagaré
        balance_promissory_note = amount_promissory_note - relationship_by_promissory_note.get(str(promissory_note_data.promissory_note_id), 0)
        if new_amount_promissory_note > balance_promissory_note:
            logger.error(f"# Saldo del Pagare excedido --> Saldo:{ balance_promissory_note} --- Por Aplicar: {new_amount_promissory_note}")
            return False, ErrorMessage.AMOUNT_TO_RELATE_EXCEED_PROMISSORY_NOTE.value

        # Verificamos saldos por cada Factura involucrada

        # Obtenemos el Monto Aplicado de la Factura       
        invoices_data = [{"invoice_id": id, "amount_applied": [invoice_balance_repository.calc_invoice_balance(id)]} for id in invoice_ids]

        # La función calc_invoice_balance devuelve el Saldo y el Subtotal de la factura
        #Para obtener el monto pagado debemos realizar la resta de estos Subtotal - Saldo
        for item_invoice in invoices_data:
            amount_tuple = item_invoice["amount_applied"][0]
            item_invoice["amount_applied"] = round(Decimal(amount_tuple[1]),2) - round(Decimal(amount_tuple[0]),2)

        for id_factura, neto in new_amount_invoice.items():
            monto_factura_total = int(next(item_invoice['amount_applied'] for item_invoice in invoices_data if item_invoice.get('invoice_id') == id_factura))
            balance_invoice = monto_factura_total - relationship_by_invoice.get(id_factura, 0)[0]

            if neto > balance_invoice:
                logger.error(f"# Saldo del la Factura excedido --> Saldo:{balance_invoice} --- Por Aplicar: {new_amount_promissory_note}")
                return False, ErrorMessage.INCOM_AMOUNT_EXCEED_INVOICE.value

        return True, None
    except Exception as e:
        logger.error(f"Unexpected error in validate_amount_to_relate: {e}")
        return False, e


def invoice_promissory_note_notification(data, structure, session, event, invoice_ids = None):
    data_send = []
    try:
        # Se eliminan duplicados de los IDs de pagarés y se convierte a lista
        invoice_promissory_notes_ids = list(set(data))

        # Se itera sobre cada ID único de pagaré
        for id in invoice_promissory_notes_ids:
            new_structure = deepcopy(structure)  # Se hace una copia del diccionario original para no modificarlo directamente

            # Se obtiene la información relacionada al pagaré para armar la notificación
            data_promissory_notification = InvoicePromissoryNoteRepository(session).get_invoice_promissory_note_notification(id, invoice_ids)

            # Verifica si el tipo de notificación es alguno de los tipos permitidos
            if structure.get("name") in [NOTIFICATION_PROMISSORY, NOTIFICATION_PROMISSORY_CREATE, NOTIFICATION_PROMISSORY_UPDATE, NOTIFICATION_PROMISSORY_DELETE]:
                # Determina el título de la notificación según el tipo
                title = "Desaplicación de pagaré" if structure.get("name") == NOTIFICATION_PROMISSORY_DELETE else "Resumen de Aplicación de pagaré"

                total_pagado = Decimal(str(data_promissory_notification.get("total_pagado", "0") or "0"))
                related_amount = Decimal(str(data_promissory_notification.get("related_amount", "0") or "0"))

                # 👇 aplica la lógica: resta en DELETE, suma en el resto
                total_pagado = (total_pagado - related_amount) if structure.get("name") == NOTIFICATION_PROMISSORY_DELETE else (total_pagado + related_amount)
                total_pagado = total_pagado.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                
                # Construye el contenido HTML del correo con los datos del pagaré
                html_mail = build_promissory_note_html(
                    title=title,
                    customer_name=data_promissory_notification.get("customer_name", "---"),
                    name=data_promissory_notification.get("name", "---"),
                    short_name=data_promissory_notification.get("short_name", "---"),
                    reference=data_promissory_notification.get("reference", "---"),
                    promissory_note_type=data_promissory_notification.get("promissory_note_type", "---"),
                    expiration_date=data_promissory_notification.get("expiration_date", "---"),
                    total_amount=data_promissory_notification.get("total_amount", "---"),
                    formatted_folio=data_promissory_notification.get("formatted_folio", "---"),
                    related_amount=data_promissory_notification.get("related_amount", "---"),
                    invoice_pro=data_promissory_notification.get("invoice_promissory_note_date", "---"),
                    user=data_promissory_notification.get("user", "---"),
                    total_pagado=total_pagado,
                )
             
            # Prepara la estructura para enviar la notificación
            new_structure.pop('name', None)                 # Elimina la clave 'name' si existe
            new_structure['notification_id'] = uuid7()      # Asigna un nuevo UUID a la notificación
            new_structure['content'][0]['value']= html_mail # Asigna el HTML generado como contenido
            del new_structure['content'][0]['key']          # Elimina la clave 'key' del contenido
            
            # Convierte la estructura en cadena (si es necesario) y la empaqueta para el envío
            new_structure = {'notification_data': replace_to_str(new_structure)}
            data_send.append( {
                'event': 'notifications.notification.send.in',
                'data': new_structure
            })
            
        
        return data_send

    except Exception as e:
        logger.error(f"invoice_promissory_note_notification: {e}")
        return {}
