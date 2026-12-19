from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import uvicorn
from pathlib import Path

from app.dependencies import get_redis_client
from app.api import api_router
from app.exceptions.exception_handler import register_exception_handlers

@asynccontextmanager
async def lifespan(app: FastAPI):
    manager = get_redis_client()
    client = await manager.get_redis()
    await client.ping()
    print("Connection established to Redis!")

    yield

    await manager.close()
    print("Connection to Redis closed!")


def create_app() -> FastAPI:
    # Mount the app
    app = FastAPI(
        title = "Tax Document Collector API",
        description="API service to track and manage tax documents submitted by clients. Automates tax document ingestion, OCR text extraction, and AI classification.",
        version = "0.0.1",
        lifespan=lifespan
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_headers=["*"],
        allow_methods=["*"]
    )

    app.include_router(api_router)
    register_exception_handlers(app)

    @app.get("/")
    async def root():
        return ({"message":"Tax Documentation API is up and running"})

    # Health check API
    @app.get("/health")
    async def health_check():
        return ({"status": "healthy"})

    # Mount local dir for file uploads
    UPLOAD_ROOT = Path("/app/app/uploads")
    UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=UPLOAD_ROOT), name="uploads")

    return app

app = create_app()

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)