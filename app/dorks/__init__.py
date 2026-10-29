"""
Dork Knowledge Base and Safe Query Chaining Package.
"""

from __future__ import annotations

from app.dorks.dork_catalogue import (
    get_all_catalogued_sources,
    get_all_dork_templates,
    get_blocked_dork_templates,
    get_dork_ingester,
    get_dork_template_by_id,
    get_safe_dork_templates,
)
from app.dorks.dork_classifier import classify_dork_template
from app.dorks.dork_safety import (
    check_sensitive_keywords,
    render_dork_template,
    validate_placeholders,
)
from app.dorks.models import (
    ClassificationResult,
    DorkCategory,
    DorkExecutionOutput,
    DorkSafetyStatus,
    DorkSource,
    DorkSourceType,
    DorkTemplate,
    QueryExecution,
)
from app.dorks.provenance import (
    build_provenance_attribution,
    compute_sha256,
    generate_dork_id,
    generate_source_id,
)
from app.dorks.query_planner import (
    MAX_DORK_QUERIES_PER_INVESTIGATION,
    PlannedDorkQuery,
    get_planner_summary_message,
    plan_dork_queries_for_clues,
)
from app.dorks.repository_ingester import RepositoryIngester

__all__ = [
    "MAX_DORK_QUERIES_PER_INVESTIGATION",
    "ClassificationResult",
    "DorkCategory",
    "DorkExecutionOutput",
    "DorkSafetyStatus",
    "DorkSource",
    "DorkSourceType",
    "DorkTemplate",
    "PlannedDorkQuery",
    "QueryExecution",
    "RepositoryIngester",
    "build_provenance_attribution",
    "check_sensitive_keywords",
    "classify_dork_template",
    "compute_sha256",
    "generate_dork_id",
    "generate_source_id",
    "get_all_catalogued_sources",
    "get_all_dork_templates",
    "get_blocked_dork_templates",
    "get_dork_ingester",
    "get_dork_template_by_id",
    "get_planner_summary_message",
    "get_safe_dork_templates",
    "plan_dork_queries_for_clues",
    "render_dork_template",
    "validate_placeholders",
]
