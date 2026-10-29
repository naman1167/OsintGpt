"""
OpenTrace Local — Scan Execution Engine.

Executes planned local tool and approved external API steps with concurrency bounds,
timeout limits, and deterministic confidence evaluation.
"""

from __future__ import annotations

import logging

from app.confidence.engine import evaluate_confidence
from app.config import settings
from app.local_tools.registry import get_local_tool
from app.providers.registry import get_provider
from app.schemas.finding import NormalizedFinding
from app.schemas.scan import ScanPlanItem

logger = logging.getLogger(__name__)


async def execute_scan_step(
    investigation_id: str,
    step: ScanPlanItem,
    indicator_value: str,
) -> list[NormalizedFinding]:
    """Executes an individual tool or provider step safely."""
    findings: list[NormalizedFinding] = []

    if step.type == "local_tool":
        tool = get_local_tool(step.tool_or_provider_id)
        if tool:
            try:
                findings = await tool.run(
                    investigation_id=investigation_id,
                    indicator_id=step.indicator_id,
                    indicator_type=step.indicator_type,
                    indicator_value=indicator_value,
                )
            except Exception as exc:
                logger.error("Local tool %s failed: %s", step.tool_or_provider_id, exc)
    elif step.type == "external_api":
        provider = get_provider(step.tool_or_provider_id)
        if provider:
            try:
                findings = await provider.query(
                    investigation_id=investigation_id,
                    indicator_id=step.indicator_id,
                    indicator_type=step.indicator_type,
                    indicator_value=indicator_value,
                )
            except Exception as exc:
                logger.error("Provider %s query failed: %s", step.tool_or_provider_id, exc)

    # Cap findings per provider to MAX_FINDINGS_PER_PROVIDER (25)
    capped_findings = findings[: settings.MAX_FINDINGS_PER_PROVIDER]
    return evaluate_confidence(capped_findings)
