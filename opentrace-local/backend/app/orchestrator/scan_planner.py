"""
OpenTrace Local — Scan Planner.

Analyzes investigation indicators and constructs a structured scan plan for:
- Offline evidence analysis (strictly zero network)
- Local-tools scan (Sherlock, Maigret subprocesses)
- Approved external scan (Wayback, VirusTotal, URLScan with explicit approval gate)
"""

from __future__ import annotations

import hashlib
from typing import Any

from app.local_tools.registry import get_all_local_tools
from app.providers.registry import get_all_providers
from app.schemas.scan import ScanMode, ScanPlanItem, ScanPlanResponse


def _step_id(tool_id: str, indicator_id: str) -> str:
    """Generate a deterministic step ID from tool and indicator IDs."""
    raw = f"{tool_id}:{indicator_id}"
    return "step_" + hashlib.sha256(raw.encode()).hexdigest()[:8]


def plan_investigation_scans(
    investigation_id: str,
    indicators: list[dict[str, Any]],
    scan_mode: ScanMode = "Offline evidence analysis",
) -> ScanPlanResponse:
    """
    Constructs a proposed scan plan adhering strictly to the selected scan mode.
    """
    steps: list[ScanPlanItem] = []
    warnings: list[str] = []

    local_tools = get_all_local_tools()
    api_providers = get_all_providers()

    for ind in indicators:
        ind_id = str(ind.get("id", ""))
        ind_type = str(ind.get("type", ""))
        raw_val = str(ind.get("raw_value", ""))
        masked_val = raw_val[:3] + "***" if len(raw_val) > 6 else raw_val

        # 1. Offline Evidence Analysis Mode
        if scan_mode == "Offline evidence analysis":
            for tool in local_tools:
                if (
                    not tool.metadata.is_network_enabled
                    and ind_type in tool.metadata.supported_indicators
                ):
                    steps.append(
                        ScanPlanItem(
                            id=_step_id(tool.metadata.id, ind_id),
                            tool_or_provider_id=tool.metadata.id,
                            name=tool.metadata.name,
                            type="local_tool",
                            indicator_id=ind_id,
                            indicator_type=ind_type,
                            indicator_masked=masked_val,
                            requires_network=False,
                            requires_api_key=False,
                            is_key_configured=tool.is_installed(),
                            relevance_reason=f"Offline file/metadata analysis for {ind_type}",
                        )
                    )

        # 2. Local-tools Scan Mode
        elif scan_mode == "Local-tools scan":
            for tool in local_tools:
                if ind_type in tool.metadata.supported_indicators:
                    steps.append(
                        ScanPlanItem(
                            id=_step_id(tool.metadata.id, ind_id),
                            tool_or_provider_id=tool.metadata.id,
                            name=tool.metadata.name,
                            type="local_tool",
                            indicator_id=ind_id,
                            indicator_type=ind_type,
                            indicator_masked=masked_val,
                            requires_network=tool.metadata.is_network_enabled,
                            requires_api_key=False,
                            is_key_configured=tool.is_installed(),
                            relevance_reason=f"Local tool search for {ind_type} across public sources",
                        )
                    )

        # 3. Approved External Scan Mode
        elif scan_mode == "Approved external scan":
            # Local tools first
            for tool in local_tools:
                if ind_type in tool.metadata.supported_indicators:
                    steps.append(
                        ScanPlanItem(
                            id=_step_id(tool.metadata.id, ind_id),
                            tool_or_provider_id=tool.metadata.id,
                            name=tool.metadata.name,
                            type="local_tool",
                            indicator_id=ind_id,
                            indicator_type=ind_type,
                            indicator_masked=masked_val,
                            requires_network=tool.metadata.is_network_enabled,
                            requires_api_key=False,
                            is_key_configured=tool.is_installed(),
                            relevance_reason=f"Local tool search for {ind_type}",
                        )
                    )
            # External API providers
            for prov in api_providers:
                if ind_type in prov.metadata.supported_indicators:
                    vis_warn = None
                    share_warn = None
                    if prov.metadata.id == "urlscan":
                        vis_warn = "URLScan public visibility warning: submissions may be publicly indexed."
                    elif prov.metadata.id == "virustotal":
                        share_warn = "VirusTotal third-party sharing warning: hashes/URLs are shared with security vendors."

                    steps.append(
                        ScanPlanItem(
                            id=_step_id(prov.metadata.id, ind_id),
                            tool_or_provider_id=prov.metadata.id,
                            name=prov.metadata.name,
                            type="external_api",
                            indicator_id=ind_id,
                            indicator_type=ind_type,
                            indicator_masked=masked_val,
                            requires_network=True,
                            requires_api_key=prov.metadata.requires_key,
                            is_key_configured=prov.is_configured(),
                            visibility_warning=vis_warn,
                            third_party_sharing_warning=share_warn,
                            relevance_reason=f"External threat intelligence/archive query for {ind_type}",
                        )
                    )

    # Tool Routing Exclusions / Skipped Tools explanations
    all_ind_types = {str(ind.get("type", "")) for ind in indicators}
    if "username" in all_ind_types or "instagram_username" in all_ind_types:
        warnings.append("Skipped Nuclei/Amass/Subfinder/DNSTwist: input is a username, not a domain or web asset.")
        warnings.append("Skipped Hashcat: input is not a user-owned offline hash audit request.")
    if "email" in all_ind_types:
        warnings.append("Skipped Nuclei/Amass/DNSTwist: vulnerability and domain typo scanners not applicable to email clues.")
    if "domain" in all_ind_types or "url" in all_ind_types:
        warnings.append("Skipped Sherlock/Maigret/Holehe: social username and email tools not applicable to web domains.")
        warnings.append("Skipped Nuclei: active vulnerability testing requires explicit domain authorization confirmation.")
        warnings.append("Skipped Photon: domain crawling requires authorization confirmation.")
    if "image_file" in all_ind_types:
        warnings.append("Skipped Sherlock/Maigret/Amass: web/social scanners not applicable to image file inputs.")

    unconfigured_provs = [p.metadata.name for p in api_providers if p.metadata.requires_key and not p.is_configured()]
    if unconfigured_provs:
        warnings.append(f"Skipped unconfigured providers: {', '.join(unconfigured_provs[:4])} (API keys empty in settings).")

    requires_approval = scan_mode == "Approved external scan"
    if requires_approval:
        warnings.append(
            "Approved external scan requires explicit confirmation before initiating outgoing API calls."
        )

    return ScanPlanResponse(
        investigation_id=investigation_id,
        scan_mode=scan_mode,
        total_steps=len(steps),
        steps=steps,
        requires_approval=requires_approval,
        estimated_duration_seconds=len(steps) * 5,
        warnings=warnings,
    )
