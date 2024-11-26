import logging
from result import Err, Ok
from sqlmodel import select
from application.actions.custom_action import register_action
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
from domain.entities.promissory_note.promissory_notes import PromissoryNote as PromissoryNoteEntity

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


@register_action("billing-collect.invoice-promissory-note.delete.in")
def promisory_note_delete(data, context):
    try:
        with SessionManager() as session_manager:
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
        with SessionManager() as session_manager:
            print("-----------------------------")
            promissory_note_repository = PromissoryNoteRepository(session_manager)
            existing_promissory_note = (
                promissory_note_repository.promissory_get_by_invoice_promissory(
                    data["invoice_id"], data["promissory_note_id"]
                )
            )
            cat_tax_repository = CatTaxesRepository(None, session_manager)

            if not existing_promissory_note:
                return Err(ErrorMessage.PROMISSORY_NOTE_NOT_FOUND.value)

            valid, error_message = validate_amount_to_relate(
                session_manager, promissory_note_repository, data
            )
            if not valid:
                return Err(error_message)

            data_tax_number = cat_tax_repository.get_tax_number(data["cat_tax_id"])
            related_tax_amount = (
                float(data["related_amount"]) * data_tax_number.tax_number
            )

            updated_data = {
                "related_tax_amount": related_tax_amount,
                "related_amount": data["related_amount"],
                "updated_by": context["email"],
                "updated_at": pendulum.now(tz=TZ),
            }
            if "related_amount" in updated_data:
                existing_promissory_note.related_amount = float(
                    updated_data["related_amount"]
                )
            if "updated_by" in updated_data:
                existing_promissory_note.updated_by = updated_data["updated_by"]
            if "updated_at" in updated_data:
                existing_promissory_note.updated_at = updated_data["updated_at"]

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
        logger.error(f"Unexpected error in invoice_promissory_note_update: {e}")
        return Err(ErrorMessage.UNEXPECTED_ERROR.value)


def update_status_promissory_notes(session_manager, repository, promissory_note_id):
    try:
        result = repository.get_balance(promissory_note_id, "promissory_note")
        if result:
            promissory_note_details, balance = result
            if balance is not None:
                balance = float(balance)
                if balance == promissory_note_details.amount:
                    promissory_note_details.object_status_id = (
                        PromissoryNote.PENDIENTE.value
                    )
                elif balance < promissory_note_details.amount and balance > 0:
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
    try:
        balance_promissory_note = promissory_note_repository.get_balance(
            data["promissory_note_id"], "promissory_note"
        )
        if balance_promissory_note.balance < 0:
            return Err(ErrorMessage.AMOUNT_TO_RELATE_EXCEED.value)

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

        new_balance = balance_promissory_note.balance + int(
            old_data_invoice_promissory_note_related_amount
        )

        if new_balance < int(data["related_amount"]):
            return Err(ErrorMessage.AMOUNT_TO_RELATE_EXCEED.value)

        promissory_note_invoice_related = promissory_note_repository.get_balance(
            data["invoice_id"], "invoice"
        )
        invoice_payment, total_invoice = InvoiceBalanceRepository(
            session_manager.session
        ).calc_invoice_balance(data["invoice_id"])
        balance_invoice = invoice_payment - promissory_note_invoice_related
        new_balance_invoice = balance_invoice + int(
            old_data_invoice_promissory_note_related_amount
        )

        if new_balance_invoice < int(data["related_amount"]):
            return Err(ErrorMessage.AMOUNT_TO_RELATE_EXCEED.value)

        return True, None
    except Exception as e:
        logger.error(f"Unexpected error in validate_amount_to_relate: {e}")
        return False, ErrorMessage.UNEXPECTED_ERROR.value

@register_action("negotiation.promissory-notes-integration.created")
def promissory_note_replica_create(data, context):
    try:
        promissory_note = data["promissory_notes_integration"]
        if "promissory_note_integration_id" in promissory_note:
            promissory_note["promissory_note_id"] = promissory_note.pop("promissory_note_integration_id")
        
        if "contract_integration_id" in promissory_note:
            promissory_note["contract_id"] = promissory_note.pop("contract_integration_id")

        creation_date = promissory_note.get("created_at", pendulum.now(tz=TZ))
        usuario = promissory_note.get("created_by", context["email"])
        promissory_note["created_at"] = creation_date
        promissory_note["created_by"] = usuario

        with SessionManager() as session_manager:
            data_promissory_note = PromissoryNoteEntity(**promissory_note)
            promissory_note_repo = PromissoryNoteRepository(session_manager)
            promissory_note_repo.promissory_note_add(data_promissory_note)

            response = 'Promissory note created successfully'
            logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: {response}")
            return Ok(response)
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response {e}")
        return Err(f"Error creating promissory note: {e}")

@register_action("negotiation.promissory-notes-clone-integration.created")
def promissory_note_integration_replica_create(data, context):
    try:
        promissory_note = data["promissory_notes_integration"]
        if "promissory_note_integration_id" in promissory_note:
            promissory_note["promissory_note_id"] = promissory_note.pop("promissory_note_integration_id")
        
        if "contract_integration_id" in promissory_note:
            promissory_note["contract_id"] = promissory_note.pop("contract_integration_id")

        creation_date = promissory_note.get("created_at", pendulum.now(tz=TZ))
        usuario = promissory_note.get("created_by", context["email"])
        promissory_note["created_at"] = creation_date
        promissory_note["created_by"] = usuario

        with SessionManager() as session_manager:
            data_promissory_note = PromissoryNoteEntity(**promissory_note)
            promissory_note_repo = PromissoryNoteRepository(session_manager)
            promissory_note_repo.promissory_note_add(data_promissory_note)

            response = 'Promissory note created successfully'
            logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: {response}")
            return Ok(response)
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response {e}")
        return Err(f"Error creating promissory note: {e}")

@register_action("negotiation.promissory-notes-integration.updated")
def promissory_note_replica_update(data, context):
    try:
        promissory_note = data["promissory_notes_integration"]
        if "promissory_note_integration_id" in promissory_note:
            promissory_note["promissory_note_id"] = promissory_note.pop("promissory_note_integration_id")
        
        if "contract_integration_id" in promissory_note:
            promissory_note["contract_id"] = promissory_note.pop("contract_integration_id")
        
        update_date = promissory_note.get("updated_at", pendulum.now(tz=TZ))
        usuario = promissory_note.get("updated_by", context["email"])
        promissory_note["updated_at"] = update_date
        promissory_note["updated_by"] = usuario
        data_promissory_note = PromissoryNoteEntity(**promissory_note)

        with SessionManager() as session_manager:
            promissory_note_repo = PromissoryNoteRepository(session_manager)
            promissory_note_repo.promissory_note_integration_update(data_promissory_note)

            response = 'Promissory note updated successfully'
            logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: {response}")
            return Ok(response)
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response {e}")
        return Err(f"Error updating promissory note: {e}")

@register_action("negotiation.promissory-notes-clone-integration.updated")
def promissory_note_integration_replica_update(data, context):
    try:
        promissory_note = data["promissory_notes_integration"]
        if "promissory_note_integration_id" in promissory_note:
            promissory_note["promissory_note_id"] = promissory_note.pop("promissory_note_integration_id")
        
        if "contract_integration_id" in promissory_note:
            promissory_note["contract_id"] = promissory_note.pop("contract_integration_id")
        
        update_date = promissory_note.get("updated_at", pendulum.now(tz=TZ))
        usuario = promissory_note.get("updated_by", context["email"])
        promissory_note["updated_at"] = update_date
        promissory_note["updated_by"] = usuario
        data_promissory_note = PromissoryNoteEntity(**promissory_note)

        with SessionManager() as session_manager:
            promissory_note_repo = PromissoryNoteRepository(session_manager)
            promissory_note_repo.promissory_note_integration_update(data_promissory_note)

            response = 'Promissory note updated successfully'
            logger.info(f"request_id: {context['request_id']} - sending response: SUCCESS: {response}")
            return Ok(response)
    except Exception as e:
        logger.error(f"request_id: {context['request_id']} - sending response {e}")
        return Err(f"Error updating promissory note: {e}")
