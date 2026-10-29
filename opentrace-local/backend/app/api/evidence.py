"""
OpenTrace Local — Evidence Files API Router.

Handles evidence upload, SHA-256 computation, and TTL retention records.
"""

from __future__ import annotations

import datetime
import os
import uuid
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.config import settings
from app.db import get_db
from app.normalization.normalizers import compute_sha256
from app.security.mime_validator import validate_image_upload

router = APIRouter(prefix="/api/investigations/{investigation_id}/evidence", tags=["evidence"])


@router.post("/upload")
async def upload_evidence_file(
    investigation_id: str,
    file: UploadFile = File(...),  # noqa: B008
    notes: str = Form(""),  # noqa: B008
) -> dict[str, Any]:
    """Uploads a local image or screenshot evidence file with tamper-evident hashing."""
    db = await get_db()
    inv = await db.investigations.find_one({"id": investigation_id})
    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found")

    content = await file.read()
    filename = file.filename or "evidence.bin"

    # Validate image
    validation_info = validate_image_upload(content, filename)
    file_hash = compute_sha256(content)

    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    stored_filename = f"{uuid.uuid4().hex}_{filename}"
    stored_path = os.path.join(settings.UPLOAD_DIR, stored_filename)

    with open(stored_path, "wb") as f:
        f.write(content)

    now = datetime.datetime.now(datetime.UTC)
    expires_at = now + datetime.timedelta(hours=settings.RAW_RETENTION_HOURS)

    doc_id = str(uuid.uuid4())[:8]
    doc = {
        "_id": doc_id,
        "id": doc_id,
        "investigation_id": investigation_id,
        "filename": filename,
        "stored_path": stored_path,
        "size_bytes": len(content),
        "sha256": file_hash,
        "image_format": validation_info.get("format"),
        "dimensions": f"{validation_info.get('width')}x{validation_info.get('height')}",
        "notes": notes,
        "uploaded_at": now.isoformat(),
        "expires_at": expires_at,
    }
    await db.evidence_files.insert_one(doc)

    # Automatically add as an indicator
    ind_doc = {
        "_id": str(uuid.uuid4())[:8],
        "id": str(uuid.uuid4())[:8],
        "investigation_id": investigation_id,
        "type": "image_file",
        "raw_value": stored_path,
        "normalized_value": stored_path,
        "value_hash": file_hash,
        "notes": f"Uploaded evidence file: {filename}",
        "created_at": now.isoformat(),
    }
    await db.indicators.insert_one(ind_doc)

    return {
        "id": doc_id,
        "filename": filename,
        "sha256": file_hash,
        "size_bytes": len(content),
        "dimensions": doc["dimensions"],
        "indicator_id": ind_doc["id"],
    }


@router.get("")
async def list_evidence_files(investigation_id: str) -> list[dict[str, Any]]:
    """Lists uploaded evidence files for an investigation."""
    db = await get_db()
    cursor = db.evidence_files.find({"investigation_id": investigation_id}).sort("uploaded_at", -1)
    results = []
    async for doc in cursor:
        results.append(
            {
                "id": doc["id"],
                "filename": doc["filename"],
                "sha256": doc["sha256"],
                "size_bytes": doc["size_bytes"],
                "dimensions": doc.get("dimensions", "N/A"),
                "notes": doc.get("notes", ""),
                "uploaded_at": doc["uploaded_at"],
            }
        )
    return results
