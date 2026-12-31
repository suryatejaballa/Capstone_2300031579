
from fastapi import FastAPI
from pydantic import BaseModel
from datetime import datetime, timezone
from pathlib import Path
import os

app = FastAPI(
    title="CLOUD-223 Sample Application",
    description="Sample workload for multi-cloud deployment",
    version="1.1.0"
)

# Use a local writable directory during development.
# Docker and Kubernetes can override this with DATA_DIR=/data.
DATA_DIR = Path(
    os.getenv("DATA_DIR", str(Path(__file__).resolve().parent / "data"))
)

DATA_DIR.mkdir(parents=True, exist_ok=True)

STORAGE_FILE = DATA_DIR / "storage-test.txt"


class StorageRequest(BaseModel):
    content: str


@app.get("/")
def home():
    return {
        "project": "CLOUD-223",
        "application": "Sample Cloud Workload",
        "message": "Application is running successfully",
        "status": "running"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


@app.get("/info")
def application_info():
    return {
        "application": "CLOUD-223 Sample Application",
        "architecture": "Containerized Application",
        "deployment": "Docker and Kubernetes",
        "cloud_platform": "Multi-cloud ready"
    }


@app.post("/storage/write")
def write_storage(request: StorageRequest):
    STORAGE_FILE.write_text(request.content, encoding="utf-8")

    return {
        "success": True,
        "message": "Data stored successfully",
        "storage_path": str(STORAGE_FILE),
        "content": request.content
    }


@app.get("/storage/read")
def read_storage():
    if not STORAGE_FILE.exists():
        return {
            "success": False,
            "message": "No stored data found",
            "storage_path": str(STORAGE_FILE)
        }

    return {
        "success": True,
        "message": "Data retrieved successfully",
        "storage_path": str(STORAGE_FILE),
        "content": STORAGE_FILE.read_text(encoding="utf-8")
    }
