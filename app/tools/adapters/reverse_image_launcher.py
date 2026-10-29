"""
Reverse Image Search Launcher Adapter.

Generates MANUAL launch URLs for Google Lens, Bing Visual Search,
Yandex Images, and TinEye for a user-supplied image URL or file reference.

POLICY:
- Images are NEVER automatically uploaded by this adapter.
- Every result includes upload_required=True and an explicit privacy_warning.
- No face-search services are integrated.
- No private profile bypass or login-based search.
- OCR text from images is treated as untrusted data (possible prompt injection).
- Reverse-image matches are labelled as leads, NOT identity proof.
- Gemini may NOT use this to automatically upload images or claim a visual
  match identifies a specific person.
"""

import datetime
import urllib.parse

from app.tools.adapters.geo_base import ReverseImageLauncherResult
from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)

_COMMON_DISCLAIMER = (
    "Reverse-image search results are investigative leads only. "
    "They do NOT prove the identity of any person in the image. "
    "Do NOT claim that a visual match confirms a person's identity, "
    "location, or involvement in any activity."
)

# Provider definitions: name, URL template, upload_required, privacy_warning
_PROVIDERS: list[dict[str, object]] = [
    {
        "name": "google_lens",
        "display_name": "Google Lens",
        "url_template": "https://lens.google.com/uploadbyurl?url={url}",
        "url_uses_image_url": True,
        "upload_required": True,
        "privacy_warning": (
            "Opening this link sends the image URL to Google. "
            "Google may index the image or store query data per their privacy policy. "
            "Review https://policies.google.com/privacy before proceeding."
        ),
        "terms_url": "https://policies.google.com/terms",
        "limitations": [
            _COMMON_DISCLAIMER,
            "Google Lens does not guarantee accurate matches.",
            "Results reflect image similarity, not identity verification.",
        ],
    },
    {
        "name": "bing_visual",
        "display_name": "Bing Visual Search",
        "url_template": "https://www.bing.com/images/search?q=imgurl:{url}&view=detailv2&iss=sbi",
        "url_uses_image_url": True,
        "upload_required": True,
        "privacy_warning": (
            "Opening this link sends the image URL to Microsoft Bing. "
            "Bing may process and store image-related data. "
            "Review https://privacy.microsoft.com before proceeding."
        ),
        "terms_url": "https://www.microsoft.com/en-us/servicesagreement",
        "limitations": [
            _COMMON_DISCLAIMER,
            "Bing Visual Search results reflect image similarity, not identity proof.",
        ],
    },
    {
        "name": "yandex_images",
        "display_name": "Yandex Images",
        "url_template": "https://yandex.com/images/search?rpt=imageview&url={url}",
        "url_uses_image_url": True,
        "upload_required": True,
        "privacy_warning": (
            "Opening this link sends the image URL to Yandex. "
            "Yandex may process, store, and use image data in accordance with Russian data law. "
            "Review https://yandex.com/legal/privacy before proceeding."
        ),
        "terms_url": "https://yandex.com/legal/termsofuse",
        "limitations": [
            _COMMON_DISCLAIMER,
            "Yandex Images results reflect image similarity. They are not identity proof.",
        ],
    },
    {
        "name": "tineye",
        "display_name": "TinEye (Manual — No Free API)",
        "url_template": "https://tineye.com/search?url={url}",
        "url_uses_image_url": True,
        "upload_required": True,
        "privacy_warning": (
            "Opening this link sends the image URL to TinEye. "
            "TinEye's commercial API requires a paid subscription; this is a manual browser launch only. "
            "Review https://tineye.com/privacy before proceeding."
        ),
        "terms_url": "https://tineye.com/terms-of-service",
        "limitations": [
            _COMMON_DISCLAIMER,
            "TinEye finds visually similar images. Results do not identify individuals.",
            "TinEye API requires a paid subscription — this adapter generates manual browser links only.",
        ],
    },
]


def generate_reverse_image_url(provider_name: str, image_url: str) -> str | None:
    """
    Returns a manual reverse-image search URL for the given provider and image URL.
    Returns None if the provider is unknown.
    """
    for p in _PROVIDERS:
        if p["name"] == provider_name:
            template = str(p["url_template"])
            encoded = urllib.parse.quote(image_url, safe="")
            return template.format(url=encoded)
    return None


class ReverseImageLauncherAdapter(OSINTToolProvider):
    """
    Generates manual reverse-image search launch URLs for multiple providers.
    Zero automatic uploads. All links are for manual investigator review.
    """

    metadata = OSINTToolMetadata(
        name="reverse_image_launcher",
        display_name="Reverse Image Search Launchers (Google Lens / Bing / Yandex / TinEye)",
        description=(
            "Generates manual browser launch URLs for Google Lens, Bing Visual Search, "
            "Yandex Images, and TinEye. Images are NEVER automatically uploaded. "
            "Results are investigative leads only, not identity proof."
        ),
        supported_inputs=["image_ref", "url", "file_path"],
        risk_level="medium",
        required_api_keys=[],
        rate_limit_per_minute=1000,
        default_cache_ttl=0,
        terms_url="https://lens.google.com/",
        privacy_notes=(
            "This adapter generates manual links only. No automatic image upload occurs. "
            "Investigators control whether they open each link. Provider privacy policies apply "
            "only when the investigator manually opens the link."
        ),
        limitations_disclaimer=_COMMON_DISCLAIMER,
    )

    async def health_check(self) -> bool:
        return True

    async def execute(self, tool_input: OSINTToolInput) -> OSINTToolOutput:
        image_ref = tool_input.value.strip()

        if not image_ref:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="invalid_input",
                input_type=tool_input.input_type,
                input_value=image_ref,
                error_message="Image reference (URL or file path) is required.",
                disclaimer=_COMMON_DISCLAIMER,
            )

        # Confirmation required before generating links to external services
        if not tool_input.user_confirmed:
            return OSINTToolOutput(
                provider_name=self.metadata.name,
                status="confirmation_required",
                input_type=tool_input.input_type,
                input_value=image_ref,
                error_message=(
                    "Generating reverse-image search links requires confirmation. "
                    "Opening these links will send the image URL to external providers."
                ),
                disclaimer=_COMMON_DISCLAIMER,
            )

        now = datetime.datetime.now(datetime.UTC).isoformat()
        evidence_items: list[OSINTEvidenceData] = []

        for provider in _PROVIDERS:
            provider_name = str(provider["name"])
            display_name = str(provider["display_name"])
            privacy_warning = str(provider["privacy_warning"])
            terms_url = str(provider.get("terms_url", ""))
            raw_lims = provider.get("limitations")
            limitations = (
                [str(x) for x in raw_lims] if isinstance(raw_lims, list) else [_COMMON_DISCLAIMER]
            )

            launch_url = generate_reverse_image_url(provider_name, image_ref)
            if launch_url is None:
                continue

            result = ReverseImageLauncherResult(
                local_image_hash=None,  # Populated by image_context_adapter if used
                image_dimensions=None,
                metadata_summary={},
                ocr_summary=None,
                provider=display_name,
                launch_url=launch_url,
                upload_required=True,
                privacy_warning=privacy_warning,
                created_at=now,
                status="manual_action_required",
            )

            ev = OSINTEvidenceData(
                source_url=terms_url,
                source_domain=urllib.parse.urlparse(launch_url).netloc,
                source_type="reverse_image_search_launcher",
                title=f"Reverse Image Search: {display_name}",
                snippet_or_excerpt=(
                    f"Provider: {display_name} | "
                    f"Manual Link: {launch_url} | "
                    f"⚠️ {privacy_warning[:80]}…"
                ),
                raw_data=result.model_dump(),
                normalized_fields={
                    "provider": display_name,
                    "launch_url": launch_url,
                    "upload_required": True,
                    "privacy_warning": privacy_warning,
                    "identity_proof": False,
                    "disclaimer": _COMMON_DISCLAIMER,
                },
                confidence="unknown",
                limitations=limitations,
            )
            evidence_items.append(ev)

        return OSINTToolOutput(
            provider_name=self.metadata.name,
            tool_version="1.0.0",
            status="manual_action_required",
            input_type=tool_input.input_type,
            input_value=image_ref,
            evidence_items=evidence_items,
            cached=False,
            disclaimer=_COMMON_DISCLAIMER,
        )
