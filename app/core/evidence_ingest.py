"""
Automatic Evidence Ingestion Engine.

Converts structured tool outputs (OSINTToolOutput / OSINTEvidenceData) into database Evidence records.

POLICIES:
- Automatic sensitive data redaction (rejection of credentials/tokens).
- Automatic content-hash generation for deduplication.
- First-pass confidence evaluation via Confidence Engine.
- Preserves tool provenance metadata (tool_name, tool_version, provider, source_url, retrieved_at).
"""

import datetime
import hashlib
import json
from typing import Any

from sqlalchemy.orm import Session

from app.core.confidence_engine import evaluate_confidence
from app.core.sensitive_data_policy import redact_sensitive_text, validate_sensitive_input
from app.models import Evidence, ToolRun
from app.tools.osint_base import OSINTToolOutput


def _compute_content_hash(source_url: str | None, title: str | None, snippet: str | None) -> str:
    norm = f"{source_url or ''}|{title or ''}|{snippet or ''}".strip().lower()
    return hashlib.sha256(norm.encode()).hexdigest()


def ingest_tool_output_to_evidence(
    db: Session,
    case_id: int,
    tool_run: ToolRun,
    tool_output: OSINTToolOutput,
) -> list[Evidence]:
    """
    Converts OSINTToolOutput items into database Evidence records automatically.
    Applies sensitive data redaction, deduplication, and initial confidence bounding.
    """
    created_records: list[Evidence] = []

    # 1. Handle sensitive_data_rejected or errored tool runs
    if tool_output.status == "sensitive_data_rejected":
        # Do NOT store sensitive inputs in raw_value or snippet
        ev = Evidence(
            case_id=case_id,
            tool_run_id=tool_run.id,
            source_url=None,
            source_domain="fraudtrace_policy",
            source_type="sensitive_data_rejected",
            title=f"Sensitive Data Rejected by Policy ({tool_output.provider_name})",
            snippet_or_excerpt="Input contained sensitive credential or secret data. Rejected.",
            raw_value="[REDACTED_SENSITIVE_INPUT]",
            normalized_value="[REDACTED_SENSITIVE_INPUT]",
            content_hash=_compute_content_hash(
                None, "sensitive_rejected", tool_output.provider_name
            ),
            status="blocked",
            confidence="low",
            verification_status="unverified",
        )
        db.add(ev)
        db.commit()
        db.refresh(ev)
        return [ev]

    for item in tool_output.evidence_items:
        # 2. Sensitive data validation on snippet and title
        san_title = (
            redact_sensitive_text(item.title)
            if item.title
            else f"Result from {tool_output.provider_name}"
        )
        san_snippet = (
            redact_sensitive_text(item.snippet_or_excerpt) if item.snippet_or_excerpt else ""
        )

        # Check raw_data dict for secrets before serializing
        raw_json_str = ""
        if item.raw_data:
            clean_raw: dict[str, Any] = {}
            for k, v in item.raw_data.items():
                v_str = str(v)
                sens_val = validate_sensitive_input(v_str)
                if sens_val.is_sensitive:
                    clean_raw[k] = "[REDACTED_SENSITIVE_DATA]"
                else:
                    clean_raw[k] = v
            raw_json_str = redact_sensitive_text(json.dumps(clean_raw))

        # 3. Content hash deduplication check
        c_hash = _compute_content_hash(item.source_url, san_title, san_snippet)
        existing = (
            db.query(Evidence)
            .filter(Evidence.case_id == case_id, Evidence.content_hash == c_hash)
            .first()
        )
        if existing:
            continue  # Duplicate evidence item already ingested

        # 4. Confidence Engine evaluation
        conf_eval = evaluate_confidence(
            signal_type=item.source_type or tool_output.provider_name,
            is_exact=True,
            has_contradiction=False,
            is_human_reviewed=False,
        )

        ev = Evidence(
            case_id=case_id,
            tool_run_id=tool_run.id,
            source_url=item.source_url,
            source_domain=item.source_domain,
            source_type=item.source_type or "osint_adapter_output",
            retrieved_at=datetime.datetime.now(datetime.UTC),
            title=san_title,
            snippet_or_excerpt=san_snippet,
            raw_value=raw_json_str or None,
            normalized_value=item.source_url or san_title,
            content_hash=c_hash,
            status="unverified_lead",
            confidence=conf_eval.confidence_level,
            verification_status="unverified",
        )
        db.add(ev)
        db.commit()
        db.refresh(ev)
        created_records.append(ev)

    return created_records
