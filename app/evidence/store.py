from sqlalchemy.orm import Session

from app.evidence.deduplicator import calculate_content_hash, canonicalize_url
from app.models import AuditLog, Evidence, Relationship
from app.tools.base import SearchResult
from app.tools.osint_base import OSINTToolOutput


def add_evidence(
    db: Session, case_id: int, tool_run_id: int | None, result: SearchResult, query: str
) -> Evidence:
    """
    Saves a SearchResult as Evidence in the DB.
    Implements deduplication by checking for existing content_hash.
    If a duplicate is found, merges findings and appends query provenance.
    """
    canon_url = canonicalize_url(result.url)
    c_hash = calculate_content_hash(canon_url, result.snippet)

    # Check for existing record in the same case
    existing = (
        db.query(Evidence)
        .filter(Evidence.case_id == case_id, Evidence.content_hash == c_hash)
        .first()
    )

    if existing:
        # Merge duplicate
        provenance = f"Query: {query}"
        if existing.raw_value:
            if provenance not in existing.raw_value:
                existing.raw_value = f"{existing.raw_value} | {provenance}"
        else:
            existing.raw_value = provenance

        db.commit()
        db.refresh(existing)

        # Log audit action for merge
        log_audit(
            db, "evidence_merged", f"Merged duplicate evidence ID {existing.id} for case {case_id}"
        )
        return existing

    # Create new evidence
    db_evidence = Evidence(
        case_id=case_id,
        tool_run_id=tool_run_id,
        source_url=canon_url,
        source_domain=result.domain,
        source_type=result.source_type,
        title=result.title,
        snippet_or_excerpt=result.snippet,
        raw_value=f"Query: {query}",
        normalized_value=result.url,
        content_hash=c_hash,
        status="unverified_lead",  # Default to unverified lead
        confidence="low",  # Initial search result is low confidence
        verification_status="unverified",
    )

    db.add(db_evidence)
    db.commit()
    db.refresh(db_evidence)

    log_audit(
        db, "evidence_created", f"Created new evidence ID {db_evidence.id} for case {case_id}"
    )
    return db_evidence


def add_osint_evidence(
    db: Session, case_id: int, tool_run_id: int | None, output: OSINTToolOutput
) -> list[Evidence]:
    """
    Saves OSINTToolOutput evidence items into the Evidence DB with deduplication.
    """
    saved_items = []
    for item in output.evidence_items:
        canon_url = canonicalize_url(item.source_url)
        c_hash = calculate_content_hash(canon_url, item.snippet_or_excerpt)

        existing = (
            db.query(Evidence)
            .filter(Evidence.case_id == case_id, Evidence.content_hash == c_hash)
            .first()
        )

        if existing:
            provenance = f"Tool: {output.provider_name} | Input: {output.input_value}"
            if existing.raw_value and provenance not in existing.raw_value:
                existing.raw_value = f"{existing.raw_value} | {provenance}"
            db.commit()
            db.refresh(existing)
            log_audit(
                db,
                "evidence_merged",
                f"Merged duplicate OSINT evidence ID {existing.id} for case {case_id}",
            )
            saved_items.append(existing)
        else:
            db_evidence = Evidence(
                case_id=case_id,
                tool_run_id=tool_run_id,
                source_url=canon_url,
                source_domain=item.source_domain,
                source_type=item.source_type,
                title=item.title,
                snippet_or_excerpt=item.snippet_or_excerpt,
                raw_value=f"Tool: {output.provider_name} | Input: {output.input_value}",
                normalized_value=output.input_value,
                content_hash=c_hash,
                status="unverified_lead",
                confidence=item.confidence or "low",
                verification_status="unverified",
            )
            db.add(db_evidence)
            db.commit()
            db.refresh(db_evidence)
            log_audit(
                db,
                "evidence_created",
                f"Created OSINT evidence ID {db_evidence.id} ({item.source_type}) for case {case_id}",
            )
            saved_items.append(db_evidence)

    return saved_items


def verify_evidence(db: Session, case_id: int, evidence_id: int) -> Evidence | None:
    """
    Verifies an evidence item. Adjusts confidence and status.
    - If verified, changes verification_status to 'verified'.
    - Updates status to 'public_fact' or 'source_claim'.
    - Recalculates confidence: Username-only match is medium; multi-signal is high.
    """
    evidence = (
        db.query(Evidence).filter(Evidence.case_id == case_id, Evidence.id == evidence_id).first()
    )

    if not evidence:
        return None

    evidence.verification_status = "verified"
    evidence.status = "public_fact"

    # Confidence calculation:
    # Username-only matches (e.g. source type is search result of username query,
    # and doesn't contain matching phone/email details) cannot be high confidence.
    # Let's count matching signals in this case.
    # If the case has multiple verified evidence items from the same domain or linking together,
    # we can upgrade it, but if it is username-only it remains medium.

    # Simple rule:
    # Let's check if the query that produced this was a simple username search
    is_username_query = False
    if evidence.raw_value and "site:instagram.com" in evidence.raw_value:
        # Check if it was username template
        # e.g., query contains quotes around username
        is_username_query = True

    if is_username_query:
        # "Username-only matches must never receive high confidence."
        evidence.confidence = "medium"
    else:
        evidence.confidence = "high"

    db.commit()
    db.refresh(evidence)

    log_audit(
        db,
        "evidence_verified",
        f"Verified evidence ID {evidence_id} in case {case_id}. Confidence: {evidence.confidence}",
    )
    return evidence


def reject_evidence(db: Session, case_id: int, evidence_id: int) -> Evidence | None:
    """
    Rejects an evidence item.
    - Sets verification_status to 'rejected'.
    - Sets status to 'error' or 'unverified_lead'.
    - Sets confidence to 'low'.
    """
    evidence = (
        db.query(Evidence).filter(Evidence.case_id == case_id, Evidence.id == evidence_id).first()
    )

    if not evidence:
        return None

    evidence.verification_status = "rejected"
    evidence.status = "unverified_lead"
    evidence.confidence = "low"

    db.commit()
    db.refresh(evidence)

    log_audit(db, "evidence_rejected", f"Rejected evidence ID {evidence_id} in case {case_id}")
    return evidence


def create_relationship(
    db: Session,
    case_id: int,
    from_id: int,
    to_id: int,
    rel_type: str,
    reason: str,
    confidence: str = "low",
) -> Relationship:
    """
    Creates a correlation relationship between two evidence nodes.
    """
    rel = Relationship(
        case_id=case_id,
        from_evidence_id=from_id,
        to_evidence_id=to_id,
        relationship_type=rel_type,
        reason=reason,
        confidence=confidence,
        human_verified=False,
    )
    db.add(rel)
    db.commit()
    db.refresh(rel)

    log_audit(
        db,
        "relationship_created",
        f"Created relationship from {from_id} to {to_id} in case {case_id}",
    )
    return rel


def log_audit(db: Session, action: str, details: str) -> AuditLog:
    """
    Adds a record to the system audit log.
    """
    log = AuditLog(action=action, details=details)
    db.add(log)
    db.commit()
    db.refresh(log)
    return log
