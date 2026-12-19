from datetime import timedelta, datetime, timezone
from sqlmodel.ext.asyncio.session import AsyncSession
from typing import Optional

from app.exceptions.google_auth_exception import GoogleReauthRequiredError
from app.models.entities import google_tokens as GoogleToken

class AdminRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    def _to_naive_utc(self, dt: datetime) -> datetime:
        if dt.tzinfo is not None:
            return dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt

    async def get_access_token(self) -> GoogleToken:
        token_row = await self.db.get(GoogleToken, 1)
        if token_row is None or not token_row.refresh_token:
            raise GoogleReauthRequiredError("Google token not found; re-authentication required")
        expires_at_naive = self._to_naive_utc(token_row.expires_at) if token_row.expires_at is not None else None
        if not token_row.access_token or expires_at_naive is None or expires_at_naive <= datetime.utcnow() + timedelta(seconds=60):
            token_row.access_token = ""
        return token_row

    async def update_token_entry(self, token_payload: dict | GoogleToken) -> GoogleToken:        
        if isinstance(token_payload, dict):
            token_row = await self.db.get(GoogleToken, 1)
            if token_row is None:
                token_row = GoogleToken(
                    id=1,
                    access_token=token_payload["access_token"],
                    refresh_token=token_payload.get("refresh_token"),
                    scope=token_payload.get("scope")
                )
            else:
                token_row.access_token = token_payload["access_token"]
                # Preserve existing refresh_token if Google omits it on repeat auth
                if token_payload.get("refresh_token"):
                    token_row.refresh_token = token_payload["refresh_token"]
                if token_payload.get("scope"):
                    token_row.scope = token_payload["scope"]
        else:
            token_row = token_payload

        expires_in = int(token_payload.get("expires_in", 3600))
        expires_at = datetime.utcnow() + timedelta(seconds=expires_in)

        token_row.expires_at = expires_at
        token_row.updated_at = datetime.utcnow()

        self.db.add(token_row)
        await self.db.commit()
        await self.db.refresh(token_row)
        return token_row