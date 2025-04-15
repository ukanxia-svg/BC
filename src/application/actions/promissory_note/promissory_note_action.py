from decimal import Decimal
import logging
from result import Err, Ok
from uuid_extensions import uuid7
from application.actions.custom_action import register_action
from application.actions.notifications.notificactions import send_notification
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
)
from domain.utils.constants import TZ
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

                DOMAIN_EVENTS[context["event"]][0]["data"] = data_domain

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
                float(result.total_amount_promisory_note)
                if result.total_amount_promisory_note
                else 0.0
            )
            amount = float(result.amount) if result.amount else 0.0
            if (applied_amount + float(data["related_amount"])) <= amount:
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
        invoice_promissory_notes = data["invoice_promissory_notes"]
        promissory_note_id = invoice_promissory_notes[0]["promissory_note_id"]

        promissory_note_repository = PromissoryNoteRepository(session_manager)
        invoice_promissory_note_repository = InvoicePromissoryNoteRepository(session_manager)

        data_domain_invoice_promissory_note = []

        total_returned_amount = Decimal(0)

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

            DOMAIN_EVENTS[context["event"]][0]["data"] = {
                "promissory_notes": [replace_to_str(data_domain_promissory_note)],
                "relationship": data_domain_invoice_promissory_note
            }

    except Exception as e:
        logger.error(f"selected_promisory_note_delete: {e}")
        return Err(ErrorMessage.UNEXPECTED_ERROR.value)
    return Ok(OkMessage.SUCCESSFUL_OPERATION.value)

@register_action("billing-collect.invoice-promissory-note.delete.in")
def promisory_note_delete(data, context):
    try:
        with SessionManager() as session_manager:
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

                        DOMAIN_EVENTS[context["event"]][0]["data"] = {
                            "promissory_notes": [
                                replace_to_str(data_domain_promissory_note)
                            ],
                            "relationship": data_domain_invoice_promissory_note,
                        }
                        
                        return Ok(OkMessage.SUCCESSFUL_OPERATION.value)

            return Err(ErrorMessage.PROMISSORY_NOTE_LIST.value)

    except Exception as e:
        logger.error(f"promissory_note_delete: {e}")
        return Err(ErrorMessage.UNEXPECTED_ERROR.value)


@register_action("billing-collect.invoice-promissory-note.update.in")
def invoice_promissory_note_update(data, context):
    try:
        invoice_promissory_notes_ids= []
        with SessionManager() as session_manager:
            promissory_note_repository = PromissoryNoteRepository(session_manager)

            data["invoice_promissory_notes"].sort(key=lambda x: int(x["related_amount"]), reverse=False)
            total_amount = sum(Decimal(item["related_amount"]) for item in data["invoice_promissory_notes"])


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

                valid, error_message = validate_amount_to_relate(
                    session_manager, promissory_note_repository, item_invoice_promissory_note, total_amount
                )
                total_amount = total_amount - Decimal(item_invoice_promissory_note["related_amount"])
                if not valid:
                    return Err(error_message)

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

                DOMAIN_EVENTS[context["event"]][0]["data"] = data_domain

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


def validate_amount_to_relate(session_manager, promissory_note_repository, data,  applied_amount_total: Decimal = 0):
    try:
        balance_promissory_note = promissory_note_repository.get_balance(
            data["promissory_note_id"], "promissory_note"
        )
       
        old_data_invoice_promissory_note = InvoicePromissoryNoteRepository(
            session_manager
        ).get_invoice_promissory_note_once(
            data["invoice_id"], data["promissory_note_id"]
        )            

        old_data_invoice_promissory_note_related_amount = 0
        if old_data_invoice_promissory_note:
            old_data_invoice_promissory_note_related_amount = (
                old_data_invoice_promissory_note.related_amount
            )

        if applied_amount_total > Decimal(0):
            if balance_promissory_note.balance < 0:
                new_balance = Decimal(applied_amount_total)
            else:
                new_balance = balance_promissory_note.balance + Decimal(applied_amount_total)
        else:
            if balance_promissory_note.balance < 0:
                return False, ErrorMessage.AMOUNT_TO_RELATE_EXCEED.value
    
            new_balance = balance_promissory_note.balance + Decimal(
                old_data_invoice_promissory_note_related_amount
            )

        if Decimal(new_balance) < Decimal(data["related_amount"]):
            return False, ErrorMessage.AMOUNT_TO_RELATE_EXCEED.value

        logger.debug(f"# Se valida el saldo de la Factura")        

        total_paid_invoice = InvoiceBalanceRepository(session_manager.session).get_paid_invoice(data["invoice_id"])
        balance = Decimal(total_paid_invoice) - Decimal(old_data_invoice_promissory_note_related_amount) 
        balance_new = balance - (Decimal(data["related_amount"]) - old_data_invoice_promissory_note_related_amount)

        if balance_new < 0:
            return False, ErrorMessage.INCOM_AMOUNT_EXCEED_INVOICE.value

        return True, None
    except Exception as e:
        logger.error(f"Unexpected error in validate_amount_to_relate: {e}")
        return False, e


def invoice_promissory_note_notification(data, structure, session, event):
    try:
        invoice_promissory_notes_ids = list(set(data))
        for id in invoice_promissory_notes_ids:
            new_structure = structure.copy() 
            data_promissory_notification = InvoicePromissoryNoteRepository(session).get_invoice_promissory_note_notification(id)
            
            new_structure.pop('name', None) 
            new_structure['notification_id'] = uuid7()

            for item in new_structure.get('content', []): 
                item['value'] = data_promissory_notification.get(item['key'], '---')
                del item['key']
            
            new_structure = {'notification_data': replace_to_str(new_structure)}
            send_notification(new_structure, event)

    except Exception as e:
        logger.error(f"invoice_promissory_note_notification: {e}")
