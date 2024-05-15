from result import Ok, Err
import pendulum
from domain.utils.constants import TZ
from infrastructure.session_manager import SessionManager
from application.actions.custom_action import register_action
from domain.utils.constants import ErrorCode
from domain.entities.catalogs.subjects import Subjects
from domain.entities.catalogs.subject_subsidiary_documents import SubjectsSubsidiaryDocuments
from domain.entities.filter import FilterSubjects
from domain.repositories.motivos.subjects_repository import SubjectsRepository, SubjectsDocumentsSubsidiaryRepository

@register_action("billing-collect.subjects.create.in")
def subject_create(information, context):
    with SessionManager() as session_manager:
        usuario = context["email"]
        data_subjects = Subjects(**information)
        subjects_repository = SubjectsRepository(session_manager)
        data_subjects.updated_by = usuario
        data_subjects.created_by = usuario
        data_subjects.created_at = pendulum.now(tz=TZ)
        data_subjects.updated_at = pendulum.now(tz=TZ)
        subjects_repository.subjects_create(data_subjects)

        return Ok("Subject created")

@register_action("billing-collect.subjects-by-documents-subsidiary.create.in")
def subject_subsidiary_documents_create(information, context):
    with SessionManager() as session_manager:
        usuario = context["email"]
        data_subject_subsidiary_documents = SubjectsSubsidiaryDocuments(**information)
        subject_subsidiary_documents_repository = SubjectsDocumentsSubsidiaryRepository(session_manager)
        data_subject_subsidiary_documents.updated_by = usuario
        data_subject_subsidiary_documents.created_by = usuario
        data_subject_subsidiary_documents.created_at = pendulum.now(tz=TZ)
        data_subject_subsidiary_documents.updated_at = pendulum.now(tz=TZ)
        subject_subsidiary_documents_repository.subject_subsidiary_documents_add(data_subject_subsidiary_documents)

        return Ok("Sbject whit Document and Subsidiary created")
    
@register_action("billing-collect.subject.update.in")
def subjects_update(information, context):
    usuario = context["email"]
    subject_id = information.get('subject_id')

    update_fields = {
        "name": information.get("name"),
        "short_name": information.get("short_name"),
        "long_name": information.get("long_name"),
        "object_status_id": information.get("object_status_id"),
        "updated_by": usuario,
        "updated_at": pendulum.now(tz=TZ)
    }
    with SessionManager() as session_manager:
        subjects_repo = SubjectsRepository(session_manager=session_manager)
        updated_subject = subjects_repo.subjects_update(subject_id, update_fields)
        if updated_subject is None:
            return Err("No subject found with the provided ID or no updates were necessary.")

        return Ok("Subject updated successfully")
    
@register_action("billing-collect.subjects-by-documents-subsidiary.update.in")
def subject_subsidiary_documents_update(information, context):
    usuario = context["email"]
    subject_subsidiary_document_id = information.get('subject_subsidiary_document_id')

    update_fields = {
        "subject_id": information.get("subject_id"),
        "cat_document_type_id": information.get("cat_document_type_id"),
        "subsidiary_id": information.get("subsidiary_id"),
        "object_status_id": information.get("object_status_id"),
        "updated_by": usuario,
        "updated_at": pendulum.now(tz=TZ)
    }
    with SessionManager() as session_manager:
        subject_subsidiary_documents_repo = SubjectsDocumentsSubsidiaryRepository(session_manager)
        update_subject_subsidiary_documents = subject_subsidiary_documents_repo.subject_subsidiary_documents_update(subject_subsidiary_document_id, update_fields)
        if update_subject_subsidiary_documents is None:
            return Err("No subject with subsidiaries and documents is found with the provided ID or no updates were necessary.")
        
        return Ok("Subject with Subsidiaries and Documents updated successfully")

@register_action("billing-collect.subjects-by-documents-subsidiary.search.in")
def get_subjects_by_document_and_subsidiary(_filtersbillingsubjects, context):
    filters = FilterSubjects(**_filtersbillingsubjects) if _filtersbillingsubjects else FilterSubjects()
    with SessionManager() as session_manager:
        subjects_repo = SubjectsRepository(session_manager)
        filter_results = subjects_repo.get_subjects_by_document_and_subsidiary(filters)
        return Ok(filter_results)
    
