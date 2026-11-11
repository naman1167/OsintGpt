"""
Shared helper to resolve local image file paths or safely download public http(s)
image URLs into temporary local files for local image analysis adapters.
"""

from __future__ import annotations

import contextlib
import os
import tempfile
from collections.abc import AsyncIterator

import httpx

from app.config import settings


@contextlib.asynccontextmanager
async def resolved_image_path(image_ref: str) -> AsyncIterator[tuple[str | None, str | None]]:
    """
    Yields `(local_path, error_message)` for either an existing local file path
    or a downloaded public `http(s)://` image URL (cleaned up automatically).
    """
    ref = image_ref.strip()
    if not ref:
        yield None, "Empty image reference provided."
        return

    if not ref.startswith(("http://", "https://")):
        if os.path.exists(ref):
            yield ref, None
        else:
            yield None, f"Image file not found at path '{ref}'."
        return

    max_bytes = int(getattr(settings, "MAX_IMAGE_SIZE_BYTES", 10_000_000))
    tmp_path: str | None = None
    try:
        async with httpx.AsyncClient(
            timeout=8.0,
            follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (compatible; OsintGpt/1.0)"},
        ) as client:
            resp = await client.get(ref)
            if resp.status_code != 200:
                yield None, f"Failed to fetch image URL (HTTP {resp.status_code})."
                return
            if len(resp.content) > max_bytes:
                yield None, f"Remote image exceeds max allowed size ({max_bytes} bytes)."
                return
            fd, tmp_path = tempfile.mkstemp(suffix=".jpg")
            os.close(fd)
            with open(tmp_path, "wb") as f:
                f.write(resp.content)
        yield tmp_path, None
    except Exception as exc:
        yield None, f"Error downloading image URL '{ref}': {exc!s}"
    finally:
        if tmp_path and os.path.exists(tmp_path):
            with contextlib.suppress(OSError):
                os.unlink(tmp_path)
