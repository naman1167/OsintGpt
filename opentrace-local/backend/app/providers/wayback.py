"""
OpenTrace Local — Wayback Machine Public API Provider.

Queries historical web page snapshots and CDX records from the Internet Archive.
Zero API keys required.
"""

from __future__ import annotations

import logging
import urllib.parse

import httpx

from app.normalization.normalizers import compute_sha256, normalize_domain, normalize_url
from app.providers.base import BaseProvider, ProviderMetadata
from app.schemas.finding import EvidenceItem, NormalizedFinding
from app.security.ssrf import validate_outbound_url

logger = logging.getLogger(__name__)


class WaybackMachineProvider(BaseProvider):
    metadata = ProviderMetadata(
        id="wayback",
        name="Internet Archive Wayback Machine",
        category="archive",
        supported_indicators=["url", "domain"],
        is_network_enabled=True,
        requires_key=False,
        docs_url="https://archive.org/help/wayback_api.php",
        terms_url="https://archive.org/about/terms.php",
        free_tier_status="Public Free Service (Rate-limited, respect fair use)",
        privacy_notes="Queries public Internet Archive index. Zero private data transmitted.",
        limitations="Wayback records indicate historical snapshot presence; content may be incomplete or excluded via robots.txt.",
        enabled_by_default=True,
    )

    def is_configured(self) -> bool:
        return True  # No API key needed

    async def health_check(self) -> bool:
        return True

    async def query(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        indicator_value: str,
    ) -> list[NormalizedFinding]:
        """Queries the Wayback Availability API for recent public snapshots."""
        raw_val = indicator_value.strip()
        target_url = (
            normalize_url(raw_val)
            if indicator_type == "url"
            else f"https://{normalize_domain(raw_val)}"
        )

        try:
            validate_outbound_url(target_url)
        except Exception as e:
            return [
                NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="wayback",
                    category="archive",
                    input_type=indicator_type,
                    input_hash=compute_sha256(raw_val),
                    status="error",
                    observed_value=f"SSRF validation blocked target: {e}",
                    data={"error": str(e)},
                    confidence_label="unverified",
                    confidence_reason="Target URL failed outbound security filter.",
                    warnings=["Target URL rejected by security guard."],
                )
            ]

        # Call Wayback Availability JSON API: https://archive.org/wayback/available?url=<target>
        api_url = f"https://archive.org/wayback/available?url={urllib.parse.quote(target_url)}"
        findings: list[NormalizedFinding] = []

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(api_url)
                if resp.status_code == 200:
                    data = resp.json()
                    snapshots = data.get("archived_snapshots", {})
                    closest = snapshots.get("closest")

                    if closest and closest.get("available"):
                        snapshot_url = closest.get("url", "")
                        timestamp = closest.get("timestamp", "")
                        status_code = closest.get("status", "200")

                        findings.append(
                            NormalizedFinding(
                                investigation_id=investigation_id,
                                indicator_id=indicator_id,
                                provider="wayback",
                                category="archive",
                                input_type=indicator_type,
                                input_hash=compute_sha256(raw_val),
                                status="success",
                                source_url=snapshot_url,
                                observed_value=f"Wayback snapshot from {timestamp}: {snapshot_url}",
                                data={
                                    "snapshot_url": snapshot_url,
                                    "timestamp": timestamp,
                                    "http_status": status_code,
                                    "target_url": target_url,
                                },
                                evidence=[
                                    EvidenceItem(
                                        type="url",
                                        value=snapshot_url,
                                        source="wayback_machine",
                                    )
                                ],
                                confidence_label="observed",
                                confidence_reason="Direct public observation from the Internet Archive Wayback Machine.",
                                warnings=[],
                                identity_claim=False,
                            )
                        )
                    else:
                        findings.append(
                            NormalizedFinding(
                                investigation_id=investigation_id,
                                indicator_id=indicator_id,
                                provider="wayback",
                                category="archive",
                                input_type=indicator_type,
                                input_hash=compute_sha256(raw_val),
                                status="empty",
                                observed_value=f"No public Wayback snapshots found for '{target_url}'",
                                data={"target_url": target_url},
                                confidence_label="unverified",
                                confidence_reason="No archived snapshot found in Internet Archive index.",
                                warnings=[
                                    "Absence of archive does not prove the website never existed."
                                ],
                                identity_claim=False,
                            )
                        )
                elif resp.status_code == 429:
                    findings.append(
                        NormalizedFinding(
                            investigation_id=investigation_id,
                            indicator_id=indicator_id,
                            provider="wayback",
                            category="archive",
                            input_type=indicator_type,
                            input_hash=compute_sha256(raw_val),
                            status="rate_limited",
                            observed_value="Wayback Machine API rate limit encountered.",
                            data={"http_status": 429},
                            confidence_label="unverified",
                            confidence_reason="Rate limit encountered.",
                            warnings=["Rate limited by Internet Archive."],
                        )
                    )
                else:
                    findings.append(
                        NormalizedFinding(
                            investigation_id=investigation_id,
                            indicator_id=indicator_id,
                            provider="wayback",
                            category="archive",
                            input_type=indicator_type,
                            input_hash=compute_sha256(raw_val),
                            status="error",
                            observed_value=f"Wayback Machine API error (HTTP {resp.status_code})",
                            data={"http_status": resp.status_code},
                            confidence_label="unverified",
                            confidence_reason="API error from remote service.",
                            warnings=[f"HTTP {resp.status_code} received."],
                        )
                    )
        except httpx.TimeoutException:
            findings.append(
                NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="wayback",
                    category="archive",
                    input_type=indicator_type,
                    input_hash=compute_sha256(raw_val),
                    status="error",
                    observed_value="Wayback Machine API request timed out.",
                    data={"error": "timeout"},
                    confidence_label="unverified",
                    confidence_reason="Remote server timeout.",
                    warnings=["Connection timed out."],
                )
            )
        except Exception as exc:
            findings.append(
                NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="wayback",
                    category="archive",
                    input_type=indicator_type,
                    input_hash=compute_sha256(raw_val),
                    status="error",
                    observed_value=f"Wayback request failed: {exc}",
                    data={"error": str(exc)},
                    confidence_label="unverified",
                    confidence_reason="Unexpected connection exception.",
                    warnings=[str(exc)],
                )
            )

        return findings
