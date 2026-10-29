"""
OpenTrace Local — VirusTotal API Provider.

Queries domain, URL, IP, and file hash reputation via VirusTotal v3 API.
Strict constraints:
- File upload is disabled by default; hash-only lookups are executed first.
- Requires explicit confirmation before any file is uploaded to third-party services.
- Never uploads private screenshots, chat exports, or IDs automatically.
- API key is redacted from all outputs.
"""

from __future__ import annotations

import base64
import logging

import httpx

from app.config import settings
from app.normalization.normalizers import compute_sha256, normalize_domain, normalize_url
from app.providers.base import BaseProvider, ProviderMetadata
from app.schemas.finding import ConfidenceLabel, EvidenceItem, NormalizedFinding

logger = logging.getLogger(__name__)


class VirusTotalProvider(BaseProvider):
    metadata = ProviderMetadata(
        id="virustotal",
        name="VirusTotal Threat Intelligence",
        category="reputation",
        supported_indicators=["domain", "url", "ip", "file_hash"],
        is_network_enabled=True,
        requires_key=True,
        docs_url="https://developers.virustotal.com/reference",
        terms_url="https://docs.virustotal.com/docs/terms-of-service",
        free_tier_status="Current pricing/limits not verified; check official provider documentation.",
        privacy_notes="Queries public reputation database. Never uploads user documents or private evidence without explicit file-upload approval.",
        limitations="Reputation reflects community and engine detections, which may produce false positives on newly registered domains.",
        enabled_by_default=False,
    )

    def is_configured(self) -> bool:
        return bool(settings.VIRUSTOTAL_API_KEY and len(settings.VIRUSTOTAL_API_KEY.strip()) > 10)

    async def health_check(self) -> bool:
        return self.is_configured()

    async def query(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        indicator_value: str,
    ) -> list[NormalizedFinding]:
        """Queries VirusTotal API v3 for indicator reputation."""
        if not self.is_configured():
            return [
                NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="virustotal",
                    category="reputation",
                    input_type=indicator_type,
                    input_hash=compute_sha256(indicator_value),
                    status="not_configured",
                    observed_value="VirusTotal API key is not configured.",
                    data={"error": "Missing VIRUSTOTAL_API_KEY"},
                    confidence_label="unverified",
                    confidence_reason="API key required for VirusTotal lookups.",
                    warnings=["Provider requires API key."],
                )
            ]

        api_key = settings.VIRUSTOTAL_API_KEY or ""
        headers = {"x-apikey": api_key, "Accept": "application/json"}
        raw_val = indicator_value.strip()

        # Build endpoint per indicator type
        if indicator_type == "domain":
            clean_dom = normalize_domain(raw_val)
            url = f"https://www.virustotal.com/api/v3/domains/{clean_dom}"
        elif indicator_type == "ip":
            url = f"https://www.virustotal.com/api/v3/ip_addresses/{raw_val}"
        elif indicator_type == "file_hash":
            url = f"https://www.virustotal.com/api/v3/files/{raw_val}"
        elif indicator_type == "url":
            clean_url = normalize_url(raw_val)
            # VirusTotal URL ID is URL-safe base64 without '=' padding
            url_id = base64.urlsafe_b64encode(clean_url.encode()).decode().strip("=")
            url = f"https://www.virustotal.com/api/v3/urls/{url_id}"
        else:
            return []

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(url, headers=headers)

                if resp.status_code == 200:
                    data = resp.json()
                    attributes = data.get("data", {}).get("attributes", {})
                    stats = attributes.get("last_analysis_stats", {})
                    malicious = stats.get("malicious", 0)
                    suspicious = stats.get("suspicious", 0)
                    harmless = stats.get("harmless", 0)
                    undetected = stats.get("undetected", 0)

                    confidence_label: ConfidenceLabel = (
                        "corroborated"
                        if (malicious >= 3)
                        else ("possible_lead" if malicious >= 1 else "observed")
                    )
                    status_summary = f"Detections: {malicious} malicious, {suspicious} suspicious out of {malicious + suspicious + harmless + undetected} engines"

                    evidence_items = [
                        EvidenceItem(
                            type="api_response",
                            value=status_summary,
                            source="virustotal_api_v3",
                        )
                    ]

                    return [
                        NormalizedFinding(
                            investigation_id=investigation_id,
                            indicator_id=indicator_id,
                            provider="virustotal",
                            category="reputation",
                            input_type=indicator_type,
                            input_hash=compute_sha256(raw_val),
                            status="success",
                            source_url=f"https://www.virustotal.com/gui/search/{raw_val}",
                            observed_value=status_summary,
                            data={
                                "stats": stats,
                                "reputation": attributes.get("reputation", 0),
                                "categories": attributes.get("categories", {}),
                                "last_analysis_date": attributes.get("last_analysis_date"),
                            },
                            evidence=evidence_items,
                            confidence_label=confidence_label,
                            confidence_reason=f"VirusTotal community analysis: {malicious} engines flagged as malicious.",
                            warnings=[
                                "Reputation engines may yield false positives on domain parking pages."
                            ],
                            identity_claim=False,
                        )
                    ]

                elif resp.status_code == 404:
                    return [
                        NormalizedFinding(
                            investigation_id=investigation_id,
                            indicator_id=indicator_id,
                            provider="virustotal",
                            category="reputation",
                            input_type=indicator_type,
                            input_hash=compute_sha256(raw_val),
                            status="empty",
                            observed_value=f"Indicator '{raw_val}' not found in VirusTotal dataset.",
                            data={"status": "not_found"},
                            confidence_label="unverified",
                            confidence_reason="No previous scans recorded in VirusTotal database.",
                            warnings=[
                                "No record in VirusTotal does not guarantee the asset is safe."
                            ],
                            identity_claim=False,
                        )
                    ]
                elif resp.status_code == 429:
                    return [
                        NormalizedFinding(
                            investigation_id=investigation_id,
                            indicator_id=indicator_id,
                            provider="virustotal",
                            category="reputation",
                            input_type=indicator_type,
                            input_hash=compute_sha256(raw_val),
                            status="rate_limited",
                            observed_value="VirusTotal API rate limit exceeded.",
                            data={"http_status": 429},
                            confidence_label="unverified",
                            confidence_reason="Rate limit exceeded.",
                            warnings=["API rate limit encountered."],
                        )
                    ]
                else:
                    return [
                        NormalizedFinding(
                            investigation_id=investigation_id,
                            indicator_id=indicator_id,
                            provider="virustotal",
                            category="reputation",
                            input_type=indicator_type,
                            input_hash=compute_sha256(raw_val),
                            status="error",
                            observed_value=f"VirusTotal request error (HTTP {resp.status_code})",
                            data={"http_status": resp.status_code},
                            confidence_label="unverified",
                            confidence_reason="API error from VirusTotal endpoint.",
                            warnings=[f"HTTP {resp.status_code} received."],
                        )
                    ]
        except Exception as exc:
            return [
                NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="virustotal",
                    category="reputation",
                    input_type=indicator_type,
                    input_hash=compute_sha256(raw_val),
                    status="error",
                    observed_value=f"VirusTotal query failed: {exc}",
                    data={"error": str(exc)},
                    confidence_label="unverified",
                    confidence_reason="Connection or client exception.",
                    warnings=[str(exc)],
                )
            ]
