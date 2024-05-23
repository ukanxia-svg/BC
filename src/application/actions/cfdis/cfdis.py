from application.actions.custom_action import register_action
from domain.repositories.cfdis.cfdis import CfdisRepository
from infrastructure.session_manager import SessionManager
from domain.entities.invoice.electronic_postmark import ElectronicPostmark
from result import Ok

from domain.utils.replace_to_str import replace_to_str

@register_action("billing-collect.cfdis.get.in")
def get_cfdis(data, context):
    with SessionManager() as session_manager:
        cfdis_repository = CfdisRepository(session_manager)

        cfdis_repository.cfdi_get(
            ElectronicPostmark(**{
                "document_name": data.get("document_name"),
                "uuid_postmark": data.get("uuid_postmark"),
                "postmark_date": data.get("postmark_date")
            }),
            data.get("folio")
        )

        return Ok("Ok")