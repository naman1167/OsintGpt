import hashlib
import os

from app.config import settings
from app.tools.adapters.url_threat_base import FileHashResult
from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)


class FileHashAdapter(OSINTToolProvider):
    """
    Defensive local cryptographic file hashing adapter.
    Computes SHA-256, SHA-1, and MD5 hashes locally for user-provided files
    with size bounds and zero external data transmission.
    """

    metadata = OSINTToolMetadata(
        name="file_hash",
        display_name="Local Cryptographic File Hasher (SHA-256/SHA-1/MD5)",
        description="Local generation of cryptographic checksums (SHA-256, SHA-1, MD5) for evidence verification with zero network upload.",
        supported_inputs=["file_path", "image_ref"],
        risk_level="low",
        required_api_keys=[],
        rate_limit_per_minute=300,
        default_cache_ttl=86400,
        terms_url="https://docs.python.org/3/library/hashlib.html",
        privacy_notes="100% local calculation. Zero file data uploaded or transmitted externally.",
        limitations_disclaimer="Cryptographic hashes uniquely fingerprint file contents. A hash does not confirm maliciousness without verified threat intelligence reputation matches.",
    )

    async def health_check(self) -> bool:
        return True

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        file_path = tool_input.value.strip()

        # Validate file existence
        if not os.path.exists(file_path) or not os.path.isfile(file_path):
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="invalid_input",
                input_type=tool_input.input_type,
                input_value=file_path,
                error_message=f"Target file not found at path: '{file_path}'.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # Enforce size bounds
        file_size = os.path.getsize(file_path)
        if file_size > settings.MAX_IMAGE_SIZE_BYTES:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="invalid_input",
                input_type=tool_input.input_type,
                input_value=file_path,
                error_message=f"File size ({file_size} bytes) exceeds maximum limit of {settings.MAX_IMAGE_SIZE_BYTES} bytes.",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        # Compute SHA-256, SHA-1, MD5 in chunks
        sha256_h = hashlib.sha256()
        sha1_h = hashlib.sha1()
        md5_h = hashlib.md5()

        chunk_size = 65536
        try:
            with open(file_path, "rb") as f:
                while chunk := f.read(chunk_size):
                    sha256_h.update(chunk)
                    sha1_h.update(chunk)
                    md5_h.update(chunk)
        except Exception as e:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="error",
                input_type=tool_input.input_type,
                input_value=file_path,
                error_message=f"Error reading file for hash calculation: {e!s}",
                disclaimer=self.metadata.limitations_disclaimer,
            )

        sha256_hex = sha256_h.hexdigest()
        sha1_hex = sha1_h.hexdigest()
        md5_hex = md5_h.hexdigest()
        file_name = os.path.basename(file_path)

        limitations = [
            self.metadata.limitations_disclaimer,
            "Hashes are deterministic content fingerprints; benign files share identical hashing structures.",
        ]

        hash_res = FileHashResult(
            file_name=file_name,
            file_size_bytes=file_size,
            sha256=sha256_hex,
            sha1=sha1_hex,
            md5=md5_hex,
            confidence="high",
            limitations=limitations,
            status="success",
        )

        snippet = f"File: {file_name} ({file_size} bytes) | SHA-256: {sha256_hex[:16]}... | MD5: {md5_hex}"

        ev = OSINTEvidenceData(
            source_url=f"file://{file_name}",
            source_domain="local_filesystem",
            source_type="file_hash",
            title=f"Cryptographic Hashes: {file_name}",
            snippet_or_excerpt=snippet,
            raw_data=hash_res.model_dump(),
            normalized_fields={
                "file_name": file_name,
                "file_size_bytes": file_size,
                "sha256": sha256_hex,
                "sha1": sha1_hex,
                "md5": md5_hex,
            },
            confidence="high",
            limitations=limitations,
        )

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            tool_version="1.0.0",
            status="success",
            input_type=tool_input.input_type,
            input_value=file_path,
            evidence_items=[ev],
            cached=False,
            disclaimer=self.metadata.limitations_disclaimer,
        )
