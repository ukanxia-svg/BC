from sqlalchemy import Table, MetaData, func
from sqlmodel import select
from ..base_repository import BaseRepository
from domain.utils.constants import SCHEMA_BILLING
from datetime import datetime
from domain.utils.status_enums import Generico
from domain.entities.catalogs.object_status import ObjectStatus
from domain.entities.catalogs.subjects import Subjects
from domain.entities.catalogs.subject_subsidiary_documents import SubjectsSubsidiaryDocuments
from domain.entities.filter import FilterSubjects
import uuid

class SubjectsRepository:

    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def subjects_create(self, subjects:Subjects):
        self.session_manager.session.add(subjects)

    def subjects_update(self, subject_id, update_fields):
        existing_subject = self.session_manager.session.get(Subjects, subject_id)
        for key, value in update_fields.items():
            setattr(existing_subject, key, value)
        self.session_manager.session.merge(existing_subject)
        self.session_manager.session.commit()

        return existing_subject

    def get_subjects_by_document_and_subsidiary(self, filter: FilterSubjects):
        statement = select(Subjects).join(
            SubjectsSubsidiaryDocuments,
            Subjects.subject_id == SubjectsSubsidiaryDocuments.subject_id
        )

        if filter.document_type_id:
            statement = statement.where(SubjectsSubsidiaryDocuments.cat_document_type_id == filter.document_type_id)
        if filter.subsidiary_id:
            statement = statement.where(SubjectsSubsidiaryDocuments.subsidiary_id == filter.subsidiary_id)
        if filter.object_status_id:
            statement = statement.where(Subjects.object_status_id == filter.object_status_id)
        
        results = self.session_manager.session.exec(statement).all()

        formatted_results = [
            {
                "subject_id": subject.subject_id,
                "name": subject.name,
                "short_name": subject.short_name,
                "long_name": subject.long_name,
                "status": str(subject.object_status_id)
            }
            for subject in results
        ]

        return formatted_results
    
class SubjectsDocumentsSubsidiaryRepository:
    def __init__(self, session_manager) -> None:
        self.session_manager = session_manager

    def subject_subsidiary_documents_add(self, subjects_documents_subsidiary:SubjectsSubsidiaryDocuments):
        self.session_manager.session.add(subjects_documents_subsidiary)

    def subject_subsidiary_documents_update(self, subject_subsidiary_document_id, update_fields):
        existing_subject_subsidiary_documents = self.session_manager.session.get(SubjectsSubsidiaryDocuments, subject_subsidiary_document_id)
        for key, value in update_fields.items():
            setattr(existing_subject_subsidiary_documents, key, value)
        
        self.session_manager.session.merge(existing_subject_subsidiary_documents)
        self.session_manager.session.commit()

        return existing_subject_subsidiary_documents