import redis.asyncio as redis
from uuid import UUID
from typing import Optional
from fastapi import UploadFile, HTTPException, status

from app.clients.google_drive_client import GoogleDriveClient
from app.clients.tesseract_ocr_client import TesseractOCRClient
from app.repositories.document_repository import DocumentRepository
from app.repositories.admin_repository import AdminRepository
from app.services.client_service import ClientService
from app.models.entities import ingested_documents as TaxDocument, DocumentStatus
from app.models.entities import google_tokens as GoogleToken
from app.schemas.documents import DocumentResponse, DocumentBase
from app.schemas.clients import ClientResponse
from app.exceptions.exception_handler import GoogleReauthRequiredError

# ---------- Document Service ----------
# Service file to manage clients' tax documents
class DocumentService:
    def __init__(self, document_repository: DocumentRepository, admin_repository: AdminRepository, client_service: ClientService, google_drive_client: GoogleDriveClient, ocr_client: TesseractOCRClient, redis_client: redis.Redis) -> None:
        self.document_repository = document_repository
        self.admin_repository = admin_repository
        self.google_drive_client = google_drive_client
        self.ocr_client = ocr_client
        self.client_service = client_service
        self.redis = redis_client

    # Service function to get all the documents of a client
    async def get_client_documents(self, client_id: UUID, getReviewDocsOnly: bool) -> list[DocumentResponse]:
        cache_key = f"client:{client_id}:docs"
        # if self.redis:
        #     cached = await self.redis.get(cache_key)
        #     if cached:
        #         raw_data = json.loads(cached)
        #         return [DocumentResponse(**item) for item in raw_data]

        response = await self.document_repository.get_documents_by_client_id(client_id, getReviewDocsOnly)
        doc_response = [DocumentResponse.from_db(doc) for doc in response]

        # if self.redis:
        #     ttl = 300 + random.randint(0, 30)
        #     serialized_data = [doc.model_dump(mode="json") if hasattr(doc, "model_dump") else doc.dict() for doc in doc_response]
        #     await self.redis.setex(cache_key, ttl, json.dumps(serialized_data))

        return doc_response

    # Get document metadata from the document store
    async def get_document_by_id(self, document_id: str) -> DocumentResponse:
        document = await self._get_document_from_database(document_id)
        return DocumentResponse.from_db(document)

    # Get file content of document
    async def get_document_metadata(self, drive_file_id: str) -> DocumentBase:
        token = await self._get_access_token()
        file_detail = await self.google_drive_client.get_file_metadata(drive_file_id, token.access_token)
        return DocumentBase.from_client(file_detail)

    # Get file content of document
    async def get_document_bytes(self, document_id: str) -> bytes:
        document = await self.get_document_by_id(document_id)
        token = await self._get_access_token()
        file_bytes = await self.google_drive_client.get_file_content(document.file_id, token.access_token)
        return file_bytes

    # Delete a document record from the database and remove corresponding file from the filestore
    async def delete_document(self, document_id: str) -> None:
        document = await self._get_document_from_database(document_id)
        await self.google_drive_client.delete_file(document.file_id)
        await self.document_repository.delete_document(document)

        if self.redis:
            await self.redis.delete(f"client:{document.client_id}:docs")

    # Create a document record and upload the document content onto the clients' document store
    async def upload_client_document(self, client_id: UUID, file: UploadFile, requirement_id: Optional[UUID] = None) -> DocumentResponse:
        client = await self._get_client(client_id)
        folder_name = f"{client.primary_name}_{client.id}"
        folder_id = await self.google_drive_client.get_or_create_folder(folder_name)
        file_bytes = await file.read()
        filename = file.filename or "UntitledDoc"
        mime_type = file.content_type or "application/octet-stream"

        drive_file = await self.google_drive_client.upload_file(file_bytes=file_bytes, filename=filename, folder_id=folder_id, mime_type=mime_type)
        file_id = drive_file["id"]
        await self.google_drive_client.update_permission(file_id)

        document = TaxDocument(
            client_id=client_id,
            assigned_requirement_id=requirement_id,
            google_drive_file_id=file_id,
            file_name=filename,
            file_size_bytes=file.size,
            mime_type=file.content_type,
            status=DocumentStatus.PENDING_CLASSIFICATION,
            needs_attention=False
        )
        documentRecord = await self.document_repository.create_document(document)
        return DocumentResponse.from_db(documentRecord)

    # Private helper functions
    # Get the document record from the database and if not found raise an exception
    async def _get_document_from_database(self, document_id: str) -> TaxDocument:
        document = await self.document_repository.get_docuement_by_id(document_id)
        if not document:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document with ID {document_id} does not exist"
            )
        return document

    # Get client details from client service
    async def _get_client(self, client_id: UUID) -> ClientResponse:
        client = await self.client_service.get_client_by_id(client_id)
        if not client:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Client with ID {client_id} does not exist"
            )
        return client

    async def _get_access_token(self) -> GoogleToken:
        token = await self.admin_repository.get_access_token()
        if not token.access_token:
            access_token = await self.google_drive_client.refresh_access_token()
            if not access_token:
                raise GoogleReauthRequiredError()
            token.access_token = access_token            
            await self.admin_repository.update_token_entry(token)
        return token