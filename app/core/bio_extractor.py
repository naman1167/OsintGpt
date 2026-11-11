"""
Bio Deep Extraction & NLP Entity Mining Engine for OsintGpt.

Extracts hidden investigative selectors from profile bios and descriptions:
- Social handles (@twitter, t.me/channel, snap: @...)
- External portfolio & linktree URLs (linktr.ee, beacons.ai, github.io)
- Contact emails & phone numbers
- Location / airport codes (e.g. DEL -> BLR, NYC, London)

Architecture:
- Hybrid Local + Cloud:
  - If Ollama (qwen2.5:3b) is running locally on http://localhost:11434, leverages local AI.
  - If on live cloud deployment (Vercel/Railway), seamlessly queries Gemini Flash API.
  - Robust regex rules run first to guarantee zero misses.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx

from app.config import settings
from app.core.key_manager import key_manager

logger = logging.getLogger(__name__)

_OLLAMA_URL = "http://localhost:11434/api/generate"
_OLLAMA_MODEL = "qwen2.5:3b"

# Common airport codes and city names
_AIRPORT_CODES = {
    "DEL", "BOM", "BLR", "HYD", "MAA", "CCU", "PNQ", "AMD",
    "NYC", "SFO", "LAX", "LON", "DXB", "SIN", "BER", "PAR", "TOR"
}
_CITY_PATTERNS = [
    r"\b(?:delhi|mumbai|bangalore|bengaluru|hyderabad|pune|kolkata|chennai|gurugram|noida)\b",
    r"\b(?:london|new york|san francisco|dubai|singapore|berlin|toronto|paris)\b",
]


def extract_regex_entities(text: str, external_links: list[str] | None = None) -> list[dict[str, Any]]:
    """Extracts handles, emails, phones, domains, and locations via fast deterministic regex."""
    entities: list[dict[str, Any]] = []
    seen: set[str] = set()

    clean_text = text or ""

    # 1. Emails
    for email in re.findall(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", clean_text):
        val = email.lower().strip()
        # Avoid treating UPI handles as regular emails
        if any(val.endswith(f"@{bank}") for bank in ("okhdfcbank", "okaxis", "oksbi", "okicici", "ybl", "ibl", "axl", "paytm", "apl", "upi", "barodampay")):
            continue
        if val not in seen:
            seen.add(val)
            entities.append({
                "type": "email",
                "value": val,
                "label": f"📧 Email: {val}",
                "confidence": "high",
            })

    # 1b. Indian UPI Financial Handles (Payment IDs)
    for upi in re.findall(r"\b([a-zA-Z0-9.\-_]{2,64}@(okhdfcbank|okaxis|oksbi|okicici|ybl|ibl|axl|paytm|apl|barodampay|upi))\b", clean_text, re.IGNORECASE):
        val = upi[0].lower().strip()
        bank_suffix = upi[1].lower()
        if f"upi:{val}" not in seen:
            seen.add(f"upi:{val}")
            entities.append({
                "type": "upi_handle",
                "value": val,
                "provider": bank_suffix,
                "label": f"💳 UPI Payment Handle: {val} ({bank_suffix.upper()})",
                "confidence": "high",
            })

    # 1c. WhatsApp Links & Phone Numbers
    for wa in re.findall(r"(?:https?://)?(?:wa\.me/|api\.whatsapp\.com/send\?phone=)(\+?[0-9]{10,15})", clean_text, re.IGNORECASE):
        val = wa.strip().lstrip("+")
        if f"wa:{val}" not in seen:
            seen.add(f"wa:{val}")
            entities.append({
                "type": "phone",
                "value": f"+{val}",
                "platform": "whatsapp",
                "label": f"💬 WhatsApp Direct: +{val}",
                "confidence": "high",
            })

    # 2. Telegram links & handles
    for tg in re.findall(r"(?:t\.me/|telegram\.me/|tg:\s*@?)([a-zA-Z0-9_]{4,32})", clean_text, re.IGNORECASE):
        val = tg.strip().lstrip("@")
        key = f"tg:{val.lower()}"
        if key not in seen:
            seen.add(key)
            entities.append({
                "type": "username",
                "value": val,
                "platform": "telegram",
                "label": f"✈️ Telegram: @{val}",
                "confidence": "high",
            })

    # 3. Twitter / X handles
    for tw in re.findall(r"(?:twitter\.com/|x\.com/|(?:twitter|x):\s*@?)([a-zA-Z0-9_]{3,20})", clean_text, re.IGNORECASE):
        val = tw.strip().lstrip("@")
        key = f"twitter:{val.lower()}"
        if key not in seen:
            seen.add(key)
            entities.append({
                "type": "username",
                "value": val,
                "platform": "twitter",
                "label": f"🐦 Twitter/X: @{val}",
                "confidence": "high",
            })

    # 4. General handles with @ (excluding emails)
    for handle in re.findall(r"(?<![A-Za-z0-9._%+-])@([a-zA-Z0-9_.-]{3,30})\b", clean_text):
        val = handle.strip().lstrip("@")
        key = f"user:{val.lower()}"
        if key not in seen and not val.endswith(".com") and not val.endswith(".org"):
            seen.add(key)
            entities.append({
                "type": "username",
                "value": val,
                "platform": None,
                "label": f"👤 Mentioned Handle: @{val}",
                "confidence": "medium",
            })

    # 5. Linktree / Beacons / Bio links
    for link in (external_links or []):
        link_str = str(link).strip()
        if link_str and link_str not in seen:
            seen.add(link_str)
            label = "🔗 Bio Link"
            if "wa.me/" in link_str or "api.whatsapp.com" in link_str:
                label = "💬 WhatsApp Link"
                # Also extract phone if present
                wa_match = re.search(r"(?:wa\.me/|phone=)(\+?[0-9]{10,15})", link_str)
                if wa_match:
                    ph = wa_match.group(1).lstrip("+")
                    if f"wa:{ph}" not in seen:
                        seen.add(f"wa:{ph}")
                        entities.append({
                            "type": "phone",
                            "value": f"+{ph}",
                            "platform": "whatsapp",
                            "label": f"💬 WhatsApp Direct: +{ph}",
                            "confidence": "high",
                        })
            elif "linktr.ee" in link_str:
                label = "🌳 Linktree"
            elif "beacons.ai" in link_str:
                label = "✨ Beacons Hub"
            elif "github.com" in link_str:
                label = "🐙 GitHub"
            entities.append({
                "type": "url",
                "value": link_str,
                "label": f"{label}: {link_str}",
                "confidence": "high",
            })

    # 6. Airport codes & Locations
    for word in re.findall(r"\b[A-Z]{3}\b", clean_text):
        if word in _AIRPORT_CODES and f"loc:{word}" not in seen:
            seen.add(f"loc:{word}")
            entities.append({
                "type": "location",
                "value": word,
                "label": f"📍 Airport / City Code: {word}",
                "confidence": "medium",
            })

    for pat in _CITY_PATTERNS:
        for city in re.findall(pat, clean_text, re.IGNORECASE):
            c_cap = city.title().strip()
            if f"city:{c_cap.lower()}" not in seen:
                seen.add(f"city:{c_cap.lower()}")
                entities.append({
                    "type": "location",
                    "value": c_cap,
                    "label": f"📍 Location Mention: {c_cap}",
                    "confidence": "medium",
                })

    return entities


async def _query_ollama(prompt: str) -> str | None:
    """Attempts to query local Ollama instance if running."""
    try:
        async with httpx.AsyncClient(timeout=4.0) as client:
            resp = await client.post(
                _OLLAMA_URL,
                json={"model": _OLLAMA_MODEL, "prompt": prompt, "stream": False},
            )
            if resp.status_code == 200:
                return resp.json().get("response")
    except Exception:
        return None
    return None


async def _query_gemini(prompt: str) -> str | None:
    """Queries Gemini Flash API as cloud production brain."""
    from app.core.gemini_chat import CANDIDATE_MODELS

    api_key = key_manager.get_key("chat") or getattr(settings, "GEMINI_API_KEY", "")
    if not api_key:
        return None

    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.1, "maxOutputTokens": 512},
    }

    for model in CANDIDATE_MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(url, json=payload)
                if resp.status_code == 200:
                    key_manager.mark_success(api_key)
                    candidates = resp.json().get("candidates", [])
                    if candidates:
                        return candidates[0].get("content", {}).get("parts", [{}])[0].get("text")
                elif resp.status_code == 429:
                    key_manager.mark_exhausted(api_key)
                    break
        except Exception:
            continue
    return None


async def extract_bio_entities(
    bio_text: str,
    external_links: list[str] | None = None,
    target_handle: str | None = None,
) -> dict[str, Any]:
    """
    Executes hybrid extraction: runs deterministic regex first, then enhances
    with Local Ollama (qwen2.5:3b) or Cloud Gemini Flash for deep entity synthesis.
    """
    if not bio_text and not external_links:
        return {"entities": [], "summary": "No bio text or links provided."}

    # 1. Deterministic extraction
    regex_entities = extract_regex_entities(bio_text, external_links)

    # 2. If bio has substantial text (> 15 chars), query AI for implicit clues
    ai_entities: list[dict[str, Any]] = []
    engine_used = "regex"

    if bio_text and len(bio_text.strip()) > 15:
        prompt = (
            "You are an OSINT entity extractor. Analyze this social media bio text:\n"
            f'"{bio_text}"\n\n'
            "Extract any handles (Twitter/Instagram/Telegram/GitHub), emails, phone numbers, "
            "professions/companies, or cities mentioned.\n"
            "Output JSON ONLY as an array of objects:\n"
            '[{"type": "username"|"email"|"phone"|"location", "value": string, "label": string}]\n'
            "If none, return []."
        )

        raw_ai_text = await _query_ollama(prompt)
        if raw_ai_text:
            engine_used = f"local_ollama ({_OLLAMA_MODEL})"
        else:
            raw_ai_text = await _query_gemini(prompt)
            if raw_ai_text:
                engine_used = "gemini_cloud"

        if raw_ai_text:
            clean_json = raw_ai_text.strip()
            if clean_json.startswith("```"):
                clean_json = re.sub(r"^```(?:json)?\s*", "", clean_json)
                clean_json = re.sub(r"\s*```$", "", clean_json)
            try:
                parsed = json.loads(clean_json)
                if isinstance(parsed, list):
                    ai_entities = parsed
            except Exception:
                pass

    # Merge & deduplicate
    combined = list(regex_entities)
    seen_values = {e["value"].lower().strip() for e in regex_entities}

    for a in ai_entities:
        val = str(a.get("value", "")).strip()
        if val and val.lower() not in seen_values and len(val) >= 3:
            seen_values.add(val.lower())
            combined.append({
                "type": a.get("type", "note"),
                "value": val,
                "label": a.get("label") or f"Discovered {a.get('type')}: {val}",
                "confidence": "medium",
            })

    # Categorized lists for 1-click UI & dossier rendering
    whatsapp_numbers = [e["value"] for e in combined if e.get("type") == "phone" and e.get("platform") == "whatsapp"]
    upi_handles = [e["value"] for e in combined if e.get("type") == "upi_handle"]
    emails = [e["value"] for e in combined if e.get("type") == "email"]
    usernames = [e["value"] for e in combined if e.get("type") == "username"]

    return {
        "entities": combined,
        "whatsapp_numbers": whatsapp_numbers,
        "upi_handles": upi_handles,
        "emails": emails,
        "usernames": usernames,
        "engine_used": engine_used,
        "raw_bio": bio_text,
        "total_discovered": len(combined),
    }
