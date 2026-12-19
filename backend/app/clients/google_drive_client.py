import httpx
import logging
from typing import Dict, Any, Optional

from app.exceptions.google_auth_exception import GoogleReauthRequiredError
from app.constants.urls import GoogleClientURLs

# ---------- Google Drive Client ----------
# Client service that interfaces with Google drive APIs
class GoogleDriveClient():
    def __init__(self, root_folder: str, client_id: str, client_secret: str, refresh_token: str, redirect_url: str, base_url: str = "https://www.googleapis.com", upload_url: str = "https://www.googleapis.com/upload/drive/v3") -> None:
        self.root_folder = root_folder
        self.client_id = client_id
        self.client_secret = client_secret
        self.refresh_token = refresh_token
        self.base_url = base_url
        self.upload_url = upload_url
        self.redirect_url = redirect_url

        self._token_url = GoogleClientURLs.TOKEN_URL
        self.auth_url = GoogleClientURLs.AUTHORISE_URL
        self.scope = GoogleClientURLs.SCOPE
        self.logger = logging.getLogger(__name__)

    # Get file's metadata
    async def get_file_metadata(self, file_id:str, access_token: str) -> Dict[str, Any]:    
        url=f"{self.base_url}/drive/v3/files/{file_id}"
        params={"fields": "id, name, mimeType, size, createdTime, md5Checksum, webViewLink"}
        response = await self._send_http_request('GET', url, access_token, params=params)
        return response.json()

    # Read file bytes
    async def get_file_content(self, file_id:str, access_token: str) -> bytes:
        url=f"{self.base_url}/drive/v3/files/{file_id}"
        params={"alt":"media"}
        response = await self._send_http_request("GET", url, access_token, params=params)
        return response.content

    # Get folder id using folder_name if it exists or create a new one
    async def get_or_create_folder(self, folder_name:str) -> str:
        url = f"{self.base_url}/drive/v3/files"

        query = (
            f"name = '{folder_name}' and "
            f"mimeType = 'application/vnd.google-apps.folder' and "
            f"'{self.root_folder}' in parents and "
            f"trashed = false"
        )
        params={"q": query, "fields": "files(id)"}

        response = await self._send_http_request("GET", url, params=params)
        files = response.json().get("files", [])

        if files:
            return files[0]["id"]

        payload = {
            "name": folder_name,
            "mimeType": "application/vnd.google-apps.folder",
            "parents": [self.root_folder]
        }

        response = await self._send_http_request("POST", url, json=payload)
        return response.json()["id"]

    # Upload a file on to the client's drive
    async def upload_file(self, file_bytes: bytes, filename: str, folder_id: str, mime_type: str = "application/pdf",) -> Dict[str, Any]:
        # Step 1: Initiate resumable session with explicit parent folder ID
        init_url = f"{self.upload_url}/drive/v3/files?uploadType=resumable"
        
        metadata_payload = {
            "name": filename,
            "parents": [folder_id],  # Ensures file is created directly inside target folder
            "mimeType": mime_type,
        }

        init_res = await self._send_http_request(
            "POST",
            init_url,
            json=metadata_payload,
            headers={"Content-Type": "application/json; charset=UTF-8"},
        )
        
        # Extract session URI
        session_url = init_res.headers["Location"]

        # Step 2: Upload raw binary content
        upload_res = await self._send_http_request(
            "PUT",
            session_url,
            content=file_bytes,
            headers={"Content-Type": mime_type},
        )
        
        return upload_res.json()

    # Delete a file from the drive
    async def delete_file(self, file_id: str, soft: bool = False) -> None:
        url = f"{self.base_url}/drive/v3/files/{file_id}"

        if soft:
            # Soft delete: move to trash
            await self._send_http_request("PATCH", url, json={"trashed": True})
        else:
            # Hard delete: purge completely
            await self._send_http_request("DELETE", url)

    async def update_permission(self, file_id):
        url = f"{self.base_url}/drive/v3/files/{file_id}/permissions"
        payload = {
            "role": "reader",
            "type": "anyone"
        }
        response = await self._send_http_request("POST", url, json=payload)
        return response

    # Private methods
    # Get google drive access token when expired using its refresh token and client credentials
    async def refresh_access_token(self) -> Optional[str]:
        payload = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "refresh_token": self.refresh_token,
            "grant_type": "refresh_token",
        }

        try:
            async with httpx.AsyncClient() as client:
                res = await client.post(self._token_url, data=payload)

            if res.is_error:
                self.logger.error(
                    "Google OAuth token refresh failed (%s): %s",
                    res.status_code,
                    res.text,
                )
                if res.status_code in (400, 401):
                    raise GoogleReauthRequiredError()
                res.raise_for_status()

            data = res.json()
            self._access_token = data["access_token"]
            return self._access_token
        except httpx.RequestError as exc:
            self.logger.error("Network error while refreshing Google OAuth token: %s", exc)
            raise

    async def get_token(self, code: str) -> dict:
        payload = {
            "code": code,
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "redirect_uri": self.redirect_url,  # http://localhost:8000/api/v1/auth/google/callback
            "grant_type": "authorization_code",
        }

        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(self._token_url, data=payload)
            response.raise_for_status()
            return response.json()

    async def authorize(self) -> str:
        # auth_url = f"https://accounts.google.com/o/oauth2/v2/auth?client_id={self.client_id}&redirect_uri={self.redirect_url}&response_type=code&scope={self.scope}&access_type=offline&prompt=consent"
        base_url = self.auth_url
        access_type = "offline"
        response_type = "code"
        prompt = "consent"
        return f"{base_url}?client_id={self.client_id}&redirect_uri={self.redirect_url}&response_type={response_type}&scope={self.scope}&access_type={access_type}&prompt={prompt}"
        

    # HTTP helper method to frame http requests and make http calls
    async def _send_http_request(self, method: str, url: str, access_token: str = "", **kwargs) -> httpx.Response:
        # if not access_token:
        #     await self.refresh_access_token()

        headers = kwargs.pop("headers", {})
        headers["Authorization"] = f"Bearer {access_token}"

        async with httpx.AsyncClient() as client:
            res = await client.request(method, url, headers=headers, **kwargs)

            # If token expired, refresh and retry once
            if res.status_code == 401:
                await self.refresh_access_token()
                headers["Authorization"] = f"Bearer {self._access_token}"
                res = await client.request(
                    method, url, headers=headers, **kwargs
                )

            res.raise_for_status()
            return res