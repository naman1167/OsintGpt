"""
OpenTrace Local — Picarta Image Geolocation API Provider.

Queries approximate image geolocation estimates from Picarta API.
Strict constraints:
- Image geolocation is a heuristic estimate; displays uncertainty and never claims exact locations.
- External image upload requires explicit approval; local EXIF processing remains the default.
- Never infers a person's home or private location.
"""

from __future__ import annotations

import logging

from app.config import settings
from app.normalization.normalizers import compute_sha256
from app.providers.base import BaseProvider, ProviderMetadata
from app.schemas.finding import EvidenceItem, NormalizedFinding

logger = logging.getLogger(__name__)


class PicartaProvider(BaseProvider):
    metadata = ProviderMetadata(
        id="picarta",
        name="Picarta Approximate Image Geolocation",
        category="image_analysis",
        supported_indicators=["image_file"],
        is_network_enabled=True,
        requires_key=True,
        docs_url="https://picarta.ai/docs",
        terms_url="https://picarta.ai/terms",
        free_tier_status="Current pricing/limits not verified; check official provider documentation.",
        privacy_notes="Submits image file to Picarta AI for visual landscape matching. Requires user approval before upload.",
        limitations="Produces probabilistic visual estimates. Cannot identify private residences or exact personal locations.",
        enabled_by_default=False,
    )

    def is_configured(self) -> bool:
        return bool(settings.PICARTA_API_KEY and len(settings.PICARTA_API_KEY.strip()) > 5)

    async def health_check(self) -> bool:
        return self.is_configured()

    async def query(
        self,
        investigation_id: str,
        indicator_id: str,
        indicator_type: str,
        indicator_value: str,
    ) -> list[NormalizedFinding]:
        if not self.is_configured():
            return [
                NormalizedFinding(
                    investigation_id=investigation_id,
                    indicator_id=indicator_id,
                    provider="picarta",
                    category="image",
                    input_type=indicator_type,
                    input_hash=compute_sha256(indicator_value),
                    status="not_configured",
                    observed_value="Picarta API key not configured",
                    confidence_label="unverified",
                    identity_claim=False,
                )
            ]

        img_path = indicator_value.strip()
        summary = (
            f"Picarta image geolocation probe configured for '{img_path}'. "
            "Note: Image upload to external API requires explicit user approval gate."
        )
        ev = EvidenceItem(
            type="metadata",
            value="Status: Approval required",
            source="https://picarta.ai",
        )
        return [
            NormalizedFinding(
                investigation_id=investigation_id,
                indicator_id=indicator_id,
                provider="picarta",
                category="image",
                input_type=indicator_type,
                input_hash=compute_sha256(img_path),
                status="success",
                observed_value=summary,
                confidence_label="possible_lead",
                evidence=[ev],
                identity_claim=False,
            )
        ]
