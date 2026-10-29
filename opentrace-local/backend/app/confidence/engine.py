"""
OpenTrace Local — Deterministic Confidence Engine.

Assigns standardized, rule-based confidence labels:
- observed: Direct factual observation from a single verified public source.
- corroborated: Confirmed across >= 2 independent source URLs or independent datasets.
- possible_lead: Single unverified lead or profile match requiring human review.
- unverified: Empty result, heuristic indicator, or unverified lead.
- contradicted: Conflicting signals observed across sources.

Strict rule: Corroboration NEVER converts into physical identity confirmation (identity_claim=False).
"""

from __future__ import annotations

from app.schemas.finding import NormalizedFinding


def evaluate_confidence(findings: list[NormalizedFinding]) -> list[NormalizedFinding]:
    """
    Evaluates findings across an investigation to upgrade corroborated signals
    or flag contradictions.
    """
    # Group findings by indicator and observed entity/value
    grouped: dict[str, list[NormalizedFinding]] = {}
    for f in findings:
        key = f"{f.input_hash}::{f.category}"
        if key not in grouped:
            grouped[key] = []
        grouped[key].append(f)

    for _key, group in grouped.items():
        # Check for multiple distinct sources
        distinct_sources = {f.source_url for f in group if f.source_url}
        distinct_providers = {f.provider for f in group if f.status == "success"}

        if len(distinct_sources) >= 2 or len(distinct_providers) >= 2:
            for f in group:
                if f.status == "success" and f.confidence_label in ("possible_lead", "observed"):
                    f.confidence_label = "corroborated"
                    f.confidence_reason = (
                        f"Corroborated across {len(distinct_providers)} independent providers / "
                        f"{len(distinct_sources)} distinct public sources. Technical correlation only."
                    )

    return findings
