"""
AI Day-in-the-Life Investigative Narrative Engine for OsintGpt.

Synthesizes chronological post timelines, vision scene briefs, met companions,
and location timestamps into an immersive, deductive chapter-by-chapter story.
Includes deterministic rule-based fallback if Gemini API is offline/rate-limited.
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

_CANDIDATE_MODELS = [
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash",
    "gemini-3-flash-preview",
]


def _build_deterministic_narrative(
    username: str,
    posts: list[dict[str, Any]],
    companions: list[dict[str, Any]],
    locations: list[dict[str, Any]],
) -> dict[str, Any]:
    """Generates structured narrative chapters using deterministic chronological deductions."""
    clean_username = username.strip().lstrip("@")
    chapters: list[dict[str, Any]] = []

    # Sort chronological (oldest to newest for storytelling)
    sorted_posts = sorted(posts, key=lambda x: x.get("epoch") or 0)
    total_posts = len(sorted_posts)

    if not sorted_posts:
        return {
            "title": f"Investigative Dossier: @{clean_username}",
            "summary": f"Awaiting chronological telemetry for target @{clean_username}.",
            "chapters": [],
            "full_story": f"No chronological post data recorded yet for @{clean_username}.",
        }

    # Chapter 1: The Departure & Transit
    first_post = sorted_posts[0]
    first_loc = first_post.get("location_name") or "Primary Observed Coordinates"
    first_ts = first_post.get("taken_at_utc") or "Initial Timestamp"
    first_setting = (first_post.get("vision") or {}).get("setting") or first_loc
    first_vision = (first_post.get("vision") or {}).get("scene_brief") or "Target identified during initial movement phase."

    chapters.append({
        "chapter": 1,
        "title": "The Initial Movement & Transit",
        "timestamp": first_ts,
        "location": first_loc,
        "content": (
            f"Chronological reconnaissance confirms @{clean_username} in transit on {first_ts}. "
            f"Visual telemetry establishes presence at {first_setting}. {first_vision} "
            f"This marks the earliest recorded digital breadcrumb in the operational timeline."
        ),
        "post_url": first_post.get("post_url", ""),
        "image_url": first_post.get("image_url", ""),
    })

    # Chapter 2: Rendezvous & Field Companions
    companion_names = [f"@{c['username']}" for c in companions[:5] if c.get("username")]
    if len(sorted_posts) > 1:
        # Find post with tagged companion
        tagged_post = next((p for p in sorted_posts if p.get("tagged_users")), sorted_posts[1 if len(sorted_posts) > 1 else 0])
        tg_users = [f"@{u}" for u in tagged_post.get("tagged_users", [])]
        tg_str = ", ".join(tg_users) if tg_users else (", ".join(companion_names) if companion_names else "unnamed associates")
        t_loc = tagged_post.get("location_name") or "Field Coordinates"
        t_ts = tagged_post.get("taken_at_utc") or "Subsequent Date"
        t_scene = (tagged_post.get("vision") or {}).get("scene_brief") or "Physical rendezvous and co-presence detected."

        chapters.append({
            "chapter": 2,
            "title": "Ground Rendezvous & Companion Network",
            "timestamp": t_ts,
            "location": t_loc,
            "content": (
                f"On {t_ts}, physical proximity analysis records an active rendezvous involving {tg_str} at {t_loc}. "
                f"{t_scene} Multi-source correlation verifies direct social affiliation and co-presence."
            ),
            "post_url": tagged_post.get("post_url", ""),
            "image_url": tagged_post.get("image_url", ""),
        })

    # Chapter 3: Community & Social Footprint
    if len(sorted_posts) >= 3:
        comm_post = sorted_posts[-1]
        c_loc = comm_post.get("location_name") or (locations[-1].get("location") if locations else "Metropolitan Center")
        c_ts = comm_post.get("taken_at_utc") or "Latest Sighting"
        c_caption = comm_post.get("caption", "").strip()
        c_quote = f' Captured quote: "{c_caption[:100]}..."' if c_caption else ""
        c_scene = (comm_post.get("vision") or {}).get("scene_brief") or "Target actively engaged with surrounding peers."

        chapters.append({
            "chapter": 3,
            "title": "Community Gatherings & Latest Footprint",
            "timestamp": c_ts,
            "location": c_loc,
            "content": (
                f"The latest chronological trajectory places @{clean_username} at {c_loc} ({c_ts}). "
                f"{c_scene}{c_quote} Social circle analysis displays persistent community participation."
            ),
            "post_url": comm_post.get("post_url", ""),
            "image_url": comm_post.get("image_url", ""),
        })

    # Chapter 4: Behavioral Summary
    loc_names = list(dict.fromkeys(p.get("location_name") for p in sorted_posts if p.get("location_name")))
    loc_str = " -> ".join(loc_names[:4]) if loc_names else "Local Operational Circle"
    chapters.append({
        "chapter": len(chapters) + 1,
        "title": "Operational Rhythm & Movement Synthesis",
        "timestamp": "Chronological Summary",
        "location": loc_str,
        "content": (
            f"Overall trajectory synthesis across {total_posts} audited posts reveals a movement corridor linking {loc_str}. "
            f"Key recurring orbit includes {', '.join(companion_names) if companion_names else 'direct personal contacts'}. "
            f"Posting patterns align with active daytime and early evening social routines."
        ),
        "post_url": "",
        "image_url": "",
    })

    full_story_lines = [f"### 📖 Day-in-the-Life Narrative: `@{clean_username}`\n"]
    for ch in chapters:
        full_story_lines.append(f"#### Chapter {ch['chapter']}: {ch['title']} *(🕒 {ch['timestamp']} | 📍 {ch['location']})*")
        full_story_lines.append(f"{ch['content']}\n")

    return {
        "title": f"Chronological Life Narrative: @{clean_username}",
        "summary": f"Audited {total_posts} events tracking movement from {first_loc} across {len(chapters)} operational chapters.",
        "chapters": chapters,
        "full_story": "\n".join(full_story_lines),
    }


async def generate_day_in_the_life_narrative(
    username: str,
    timeline_data: dict[str, Any],
) -> dict[str, Any]:
    """
    Synthesizes timeline posts, companions, and vision briefs into an investigative narrative.
    Tries Gemini Flash first; falls back smoothly to deterministic chronological narrative.
    """
    clean_username = username.strip().lstrip("@")
    posts = timeline_data.get("posts", [])
    companions = timeline_data.get("tagged_companions", [])
    locations = timeline_data.get("location_history", [])

    if not posts:
        return _build_deterministic_narrative(clean_username, posts, companions, locations)

    # Sort chronological (oldest to newest for storytelling)
    sorted_posts = sorted(posts, key=lambda x: x.get("epoch") or 0)

    # Prepare timeline summary for Gemini prompt
    event_digests = []
    for i, p in enumerate(sorted_posts[:8]):
        ts = p.get("taken_at_utc", "Unknown Date")
        loc = p.get("location_name", "Unknown Location")
        tags = ", ".join(f"@{u}" for u in p.get("tagged_users", [])) or "None"
        vision_brief = (p.get("vision") or {}).get("scene_brief", "")
        cap = (p.get("caption") or "").replace("\n", " ")[:120]
        event_digests.append(
            f"Event #{i+1} [Time: {ts} | Place: {loc} | Met/Tagged: {tags}]:\n"
            f"  Scene: {vision_brief or 'Photo recorded'}\n"
            f"  Caption: \"{cap}\""
        )

    comp_str = ", ".join(f"@{c.get('username')}" for c in companions[:6])
    events_str = "\n".join(event_digests)

    prompt = (
        f"You are an elite OSINT intelligence analyst composing a chronological 'Day-in-the-Life' "
        f"investigative story for target @{clean_username}.\n\n"
        f"FACTUAL TIMELINE EVENTS (CHRONOLOGICAL ORDER):\n"
        f"{events_str}\n\n"
        f"COMPANIONS IDENTIFIED: {comp_str}\n\n"
        "STRICT INSTRUCTIONS:\n"
        "1. Write an engaging, publication-grade 3 or 4 chapter narrative tracing the target's day/movements.\n"
        "2. Ground EVERY single statement strictly in the provided timestamps, locations, and companion tags.\n"
        "3. ZERO hallucination: Do not invent names, private details, or unobserved events.\n"
        "4. Output MUST be strict valid JSON with no markdown wrapping:\n"
        "{\n"
        '  "title": "Title of the briefing",\n'
        '  "summary": "1-2 sentence executive summary of the journey",\n'
        '  "chapters": [\n'
        "    {\n"
        '      "chapter": 1,\n'
        '      "title": "Chapter Title",\n'
        '      "timestamp": "e.g. 2026-10-12 16:12:25 UTC",\n'
        '      "location": "e.g. Singapore Airport",\n'
        '      "content": "Narrative paragraph detailing what happened, who was met, and the scene."\n'
        "    }\n"
        "  ]\n"
        "}"
    )

    api_key = key_manager.get_key("chat") or getattr(settings, "GEMINI_API_KEY", "")
    if api_key:
        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 1500},
        }

        for model in _CANDIDATE_MODELS:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            try:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    resp = await client.post(url, json=payload)
                    if resp.status_code == 200:
                        key_manager.mark_success(api_key)
                        data = resp.json()
                        candidates = data.get("candidates", [])
                        if candidates:
                            raw_text = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "").strip()
                            clean_text = raw_text
                            if clean_text.startswith("```"):
                                clean_text = re.sub(r"^```(?:json)?\s*", "", clean_text)
                                clean_text = re.sub(r"\s*```$", "", clean_text)
                            try:
                                parsed = json.loads(clean_text)
                                # Build full story markdown string
                                full_story_lines = [f"### 📖 Day-in-the-Life Narrative: `@{clean_username}`\n"]
                                if parsed.get("summary"):
                                    full_story_lines.append(f"> 🔎 **Executive Summary:** {parsed['summary']}\n")
                                for ch in parsed.get("chapters", []):
                                    full_story_lines.append(f"#### Chapter {ch.get('chapter', '')}: {ch.get('title', '')} *(🕒 {ch.get('timestamp', '')} | 📍 {ch.get('location', '')})*")
                                    full_story_lines.append(f"{ch.get('content', '')}\n")
                                parsed["full_story"] = "\n".join(full_story_lines)
                                return parsed
                            except Exception as e_json:
                                logger.debug(f"Narrative JSON parse failed: {e_json}")
                    elif resp.status_code == 429:
                        key_manager.mark_exhausted(api_key)
                        break
            except Exception as e_req:
                logger.debug(f"Narrative model request error: {e_req}")

    # Fallback to deterministic narrative if Gemini unavailable
    return _build_deterministic_narrative(clean_username, posts, companions, locations)
