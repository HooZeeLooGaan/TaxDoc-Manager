import os
from fastapi import Depends
from typing import AsyncGenerator
from functools import lru_cache

from app.core.database import AsyncSessionLocal

from app.services.client_service import ClientService
from app.services.requirement_service import RequirementService
from app.services.document_service import DocumentService
from app.services.insights_service import InsightsService
from app.services.google_service import GoogleService

from app.repositories.client_repository import ClientRepository
from app.repositories.requirement_repository import RequirementRepository
from app.repositories.document_repository import DocumentRepository
from app.repositories.admin_repository import AdminRepository

from app.clients.google_drive_client import GoogleDriveClient
from app.clients.tesseract_ocr_client import TesseractOCRClient
from app.clients.redis_client import RedisClient

# ---------- Database Dependencies ----------
# Yields a database session instance per request
async def get_db() -> AsyncGenerator:
    async with AsyncSessionLocal() as session:
        yield session

# ---------- Client Dependencies ----------
# Clients to interact with external services
@lru_cache
def get_redis_client() -> RedisClient:
    base_url = os.getenv("REDIS_BASE_URL", "localhost")
    port = int(os.getenv("REDIS_PORT", 6379))
    return RedisClient(host=base_url, port=port)

@lru_cache()
def get_google_drive_client() -> GoogleDriveClient:
    base_url = os.getenv("GOOGLE_DRIVE_URL", "https://www.googleapis.com")
    upload_url = os.getenv("GOOGLE_DRIVE_UPLOAD_URL", "https://www.googleapis.com/upload")
    root_folder = os.getenv("GOOGLE_DRIVE_PARENT_FOLDER_ID")
    client_id = os.getenv("GOOGLE_DRIVE_CLIENT_ID")
    client_secret = os.getenv("GOOGLE_DRIVE_CLIENT_SECRET")
    refresh_token = os.getenv("GOOGLE_DRIVE_REFRESH_TOKEN")
    redirect_url = os.getenv("GOOGLE_DRIVE_REDIRECT_URL", "http://localhost:8000/api/v1/auth/google/callback")

    if not root_folder or not client_id or not client_secret or not refresh_token:
        raise RuntimeError("Missing required Google Drive environment variables")

    return GoogleDriveClient(root_folder=root_folder, client_id=client_id, client_secret=client_secret, refresh_token=refresh_token, redirect_url=redirect_url, base_url=base_url, upload_url=upload_url) 

@lru_cache()
def get_ocr_client() -> TesseractOCRClient:
    return TesseractOCRClient("tesseract")

# ---------- Repository Dependencies ----------
# Provides the repository layer, automatically passing the active request-scoped database session straight into its constructor.
def get_client_repository(db = Depends(get_db)) -> ClientRepository:
    return ClientRepository(db = db)

def get_requirement_repository(db = Depends(get_db)) -> RequirementRepository:
    return RequirementRepository(db = db)

def get_document_repository(db = Depends(get_db)) -> DocumentRepository:
    return DocumentRepository(db = db)

def get_admin_repository(db = Depends(get_db)) -> AdminRepository:
    return AdminRepository(db = db)

# ---------- Service Dependencies ----------
# Provides the business service layer, fully wired with its underlying repository layer dependencies.
def get_client_service(repository = Depends(get_client_repository)) -> ClientService:
    return ClientService(client_repository = repository)

def get_requirement_service(repository = Depends(get_requirement_repository), client_repository = Depends(get_client_repository)) -> RequirementService:
    return RequirementService(requirement_repository = repository, client_repository=client_repository)

def get_document_service(repository = Depends(get_document_repository), admin_repository = Depends(get_admin_repository), client_service = Depends(get_client_service), google_drive_client = Depends(get_google_drive_client), ocr_client = Depends(get_ocr_client), redis = Depends(get_redis_client)) -> DocumentService:
    return DocumentService(document_repository=repository, admin_repository=admin_repository, client_service=client_service, google_drive_client=google_drive_client, ocr_client=ocr_client, redis_client=redis)

def get_insights_service(client = Depends(get_ocr_client), google_drive_client = Depends(get_google_drive_client), document_repository = Depends(get_document_repository)) -> InsightsService:
    return InsightsService(ocr_client=client, google_drive_client=google_drive_client, document_repository=document_repository)

def get_google_service(client = Depends(get_google_drive_client), repository = Depends(get_admin_repository)):
    return GoogleService(client, repository)