from fastapi import HTTPException, status, UploadFile
from uuid import UUID
import os
from pathlib import Path

from app.repositories.client_repository import ClientRepository
from app.schemas.clients import ClientRequest, ClientResponse, CLIENT_PICTURE_ALLOWED_TYPES
from app.models.entities import clients as Client

# ---------- Client Service ----------
# Service class that contains the business logic and operations of clients
class ClientService:
    def __init__(self, client_repository: ClientRepository) -> None:
        self.repository = client_repository

    # Get a list of all clients and their details
    async def get_clients(self) -> list[ClientResponse]:
        clients = await self.repository.get_clients()
        return [ClientResponse.model_validate(client) for client in clients]

    # Get details of a client with id $client_id
    async def get_client_by_id(self, client_id: UUID) -> ClientResponse:
        client = await self.repository.get_client_by_id(client_id)
        if not client:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Client matching ID {client_id} not found"
            )
        return ClientResponse.model_validate(client)

    # Create a client with client request
    async def create_client(self, request: ClientRequest) -> ClientResponse:
        client_entity = Client(
            primary_name = request.primary_name,
            spouse_name = request.spouse_name,
            tax_year = request.tax_year
        )

        client = await self.repository.create_client(client_entity)
        return ClientResponse.model_validate(client)

    async def save_client_picture(self, client_id: UUID, picture: UploadFile):
        client = await self.repository.get_client_by_id(client_id)
        if not client:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Client matching ID {client_id} not found"
            )

        file_extension = CLIENT_PICTURE_ALLOWED_TYPES.get(picture.content_type or "")
        if not file_extension:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported image format"
            )
        
        filename = str(client_id) + file_extension
        destination = await self._upload_to_storage(filename, picture)

        client.picture_path = filename
        await self.repository.update_client(client)
        return filename

    # Delete a client record
    async def delete_client(self, client_id: UUID) -> None:
        client = await self.repository.get_client_by_id(client_id)
        if not client:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Client matching ID {client_id} not found"
            )
        await self.repository.delete_client(client)
        if client.picture_path:
            await self._delete_from_storage(client.picture_path)

    async def _upload_to_storage(self, filename: str, picture: UploadFile) -> Path:
        root = os.getenv("UPLOAD_ROOT", "/app/uploads/")
        if not root.endswith("/"):
            root = root + "/"
            
        destination = Path(root + filename)
        destination.write_bytes(await picture.read())
        return destination

    async def _delete_from_storage(self, filename) -> None:
        root = os.getenv("UPLOAD_ROOT", "/app/uploads/")
        if not root.endswith("/"):
            root = root + "/"
            
        target = Path(root + filename)
        if target:
            target.unlink(missing_ok=True)