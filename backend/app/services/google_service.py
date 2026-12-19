from app.clients.google_drive_client import GoogleDriveClient
from app.repositories.admin_repository import AdminRepository

class GoogleService:
    def __init__(self, client: GoogleDriveClient, repository: AdminRepository) -> None:
        self.client = client
        self.repository = repository

    async def get_token(self, code: str) -> None:
        token = await self.client.get_token(code)
        await self.repository.update_token_entry(token)
        return


    async def authorize(self) -> str:
        return await self.client.authorize()