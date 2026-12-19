import os
from fastapi import APIRouter, status, Depends
from fastapi.responses import RedirectResponse

from app.dependencies import get_google_service
from app.services.google_service import GoogleService

google_router = APIRouter(prefix="/google", tags=["google"])
FRONTEND_URL = "http://localhost:3000"

@google_router.get("/authorize", response_model=str, status_code=status.HTTP_200_OK)
async def authorize(service:GoogleService = Depends(get_google_service)) -> str:
    '''
    Authorize Google client with auth code flow
    '''
    # Auth url sample: https://accounts.google.com/o/oauth2/v2/auth?client_id=1000836711110-lci35fbitmhpig3iv4ka2tt6caehe114.apps.googleusercontent.com&redirect_uri=https://oauth.pstmn.io/v1/callback&response_type=code&scope=https://www.googleapis.com/auth/drive&access_type=offline&prompt=consent
    auth_url = await service.authorize()
    return auth_url 

@google_router.get("/callback", response_model=str, status_code=status.HTTP_200_OK)
async def google_auth_callback(code: str, state: str | None = None, service: GoogleService = Depends(get_google_service)):
    # Exchange code for tokens and persist them here
    # await handle_google_oauth_callback(code=code, state=state)
    await service.get_token(code)
    return RedirectResponse(url=f"{FRONTEND_URL}/", status_code=302)