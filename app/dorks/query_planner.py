"""
AI Query Planner for safe OSINT dork query selection, ranking, and deduplication.
"""

from __future__ import annotations

from typing import Any

from app.dorks.dork_catalogue import get_safe_dork_templates
from app.dorks.dork_safety import render_dork_template

MAX_DORK_QUERIES_PER_INVESTIGATION = 10
MAX_DORK_RESULTS_PER_QUERY = 10
MAX_DORK_SOURCE_DEPTH = 1
MAX_DORK_RUNTIME_SECONDS = 60

# Cache for rendered queries in the current execution session
_QUERY_CACHE: dict[str, list[dict[str, Any]]] = {}


class PlannedDorkQuery:
    """A prepared, safe dork query ready for approved execution."""

    def __init__(
        self,
        dork_id: str,
        template: str,
        rendered_query: str,
        target_type: str,
        target_value: str,
        category: str,
        relevance_reason: str,
        risk_level: str = "low",
        engine: str = "google",
    ) -> None:
        self.dork_id = dork_id
        self.template = template
        self.rendered_query = rendered_query
        self.target_type = target_type
        self.target_value = target_value
        self.category = category
        self.relevance_reason = relevance_reason
        self.risk_level = risk_level
        self.engine = engine

    def to_dict(self) -> dict[str, Any]:
        return {
            "dork_id": self.dork_id,
            "template": self.template,
            "rendered_query": self.rendered_query,
            "target_type": self.target_type,
            "target_value": self.target_value,
            "category": self.category,
            "relevance_reason": self.relevance_reason,
            "risk_level": self.risk_level,
            "engine": self.engine,
        }


def plan_dork_queries_for_clues(
    clues: list[dict[str, Any]],
    max_queries: int = MAX_DORK_QUERIES_PER_INVESTIGATION,
) -> list[PlannedDorkQuery]:
    """
    Analyzes extracted clues and selects ranked, safe dork queries from the knowledge base.
    Prevents duplicate queries and enforces investigation query budget.
    """
    planned: list[PlannedDorkQuery] = []
    seen_rendered_queries: set[str] = set()

    for clue in clues:
        c_type = clue.get("type", "")
        raw_val = clue.get("raw_value") or clue.get("normalized_value", "")
        if not raw_val or not clue.get("safe_to_process", True):
            continue

        # 1. Target: Username / Handle
        if c_type == "username":
            clean_username = raw_val.lstrip("@").strip()
            substitutions = {"username": clean_username}
            safe_templates = get_safe_dork_templates(target_type="username")

            for tmpl in safe_templates:
                rendered, is_safe, _err = render_dork_template(tmpl.template, substitutions)
                if is_safe and rendered not in seen_rendered_queries:
                    seen_rendered_queries.add(rendered)
                    planned.append(
                        PlannedDorkQuery(
                            dork_id=tmpl.dork_id,
                            template=tmpl.template,
                            rendered_query=rendered,
                            target_type="username",
                            target_value=clean_username,
                            category=tmpl.category,
                            relevance_reason=f"Public reference search for username '{clean_username}' via {tmpl.category}",
                            risk_level=tmpl.risk_level,
                            engine=tmpl.engine,
                        )
                    )
                if len(planned) >= max_queries:
                    return planned

        # 2. Target: Domain / URL
        elif c_type in ("domain", "url"):
            domain_val = (
                raw_val.replace("https://", "").replace("http://", "").split("/")[0].strip()
            )
            substitutions = {
                "domain": domain_val,
                "public_email_domain": domain_val,
                "public_url": raw_val,
            }
            safe_templates = get_safe_dork_templates(target_type="domain")

            for tmpl in safe_templates:
                # Check if placeholders can be satisfied
                phs = [p.strip("{}") for p in tmpl.placeholders]
                if all(p in substitutions for p in phs):
                    rendered, is_safe, _err = render_dork_template(tmpl.template, substitutions)
                    if is_safe and rendered not in seen_rendered_queries:
                        seen_rendered_queries.add(rendered)
                        planned.append(
                            PlannedDorkQuery(
                                dork_id=tmpl.dork_id,
                                template=tmpl.template,
                                rendered_query=rendered,
                                target_type="domain",
                                target_value=domain_val,
                                category=tmpl.category,
                                relevance_reason=f"Public reference search for domain '{domain_val}' via {tmpl.category}",
                                risk_level=tmpl.risk_level,
                                engine=tmpl.engine,
                            )
                        )
                if len(planned) >= max_queries:
                    return planned

        # 3. Target: Display Name
        elif c_type == "display_name":
            clean_display = raw_val.strip()
            substitutions = {"display_name": clean_display}
            safe_templates = get_safe_dork_templates(target_type="display_name")

            for tmpl in safe_templates:
                rendered, is_safe, _err = render_dork_template(tmpl.template, substitutions)
                if is_safe and rendered not in seen_rendered_queries:
                    seen_rendered_queries.add(rendered)
                    planned.append(
                        PlannedDorkQuery(
                            dork_id=tmpl.dork_id,
                            template=tmpl.template,
                            rendered_query=rendered,
                            target_type="display_name",
                            target_value=clean_display,
                            category=tmpl.category,
                            relevance_reason=f"Public search for display name '{clean_display}'",
                            risk_level=tmpl.risk_level,
                            engine=tmpl.engine,
                        )
                    )
                if len(planned) >= max_queries:
                    return planned

    return planned[:max_queries]


def get_planner_summary_message(planned_queries: list[PlannedDorkQuery]) -> str:
    """Generates the transparent agent explanation string for the chat timeline."""
    if not planned_queries:
        return "No safe public-search patterns required for the supplied clues."
    count = len(planned_queries)
    return (
        f"I selected {count} safe public-search patterns from the knowledge base. "
        "I excluded sensitive-data, credentials, and exploitative search patterns."
    )
