"""
Interest Profiler — Instagram persona intelligence synthesis.

Combines:
  1. Bio NLP entities (from bio_extractor)
  2. Social graph classification (from celebrity_detector)
  3. Post captions themes
  4. Hashtags

Uses Gemini to synthesise a human-readable interest profile + confidence tags.
Falls back to rule-based keyword matching when Gemini is unavailable.
"""

from __future__ import annotations

import logging
import re
from typing import Any

import httpx

from app.core.key_manager import key_manager

logger = logging.getLogger(__name__)

# ─── Category keyword mapping (rule-based fallback) ───────────────────────────
_INTEREST_KEYWORDS: dict[str, list[str]] = {
    "🏏 Cricket / Sports":    ["cricket", "ipl", "bcci", "virat", "rohit", "sachin", "dhoni",
                                "sport", "football", "soccer", "nba", "fifa", "tennis", "athletics"],
    "🎵 Music":               ["music", "song", "singer", "rapper", "dj", "playlist", "spotify",
                                "album", "musician", "band", "guitar", "bollywood", "retro"],
    "💻 Tech / Gaming":       ["tech", "gaming", "game", "programmer", "developer", "coder",
                                "ai", "python", "javascript", "startup", "hackathon", "esport"],
    "🎬 Entertainment":       ["netflix", "movie", "films", "webseries", "actor", "actress",
                                "bts", "kpop", "anime", "manga", "bollywood"],
    "✈️ Travel / Adventure":   ["travel", "wanderlust", "explore", "trip", "backpacker",
                                "adventure", "trek", "destinations", "tourism", "singapore", "dubai", "bali", "europe", "goa"],
    "💪 Fitness / Health":    ["fitness", "gym", "yoga", "workout", "bodybuilding", "diet",
                                "nutrition", "health", "run", "marathon", "crossfit"],
    "📸 Photography":         ["photography", "photographer", "photo", "lens", "nikon",
                                "canon", "lightroom", "vsco", "35mm", "portrait"],
    "🎨 Art / Design":        ["art", "design", "graphic", "illustration", "paint", "draw",
                                "creative", "animation", "sketch"],
    "👗 Fashion / Lifestyle": ["fashion", "style", "ootd", "trendy", "designer", "luxury",
                                "brand", "streetwear", "aesthetic"],
    "🍕 Food":                ["food", "foodie", "recipe", "chef", "restaurant", "biryani",
                                "cooking", "bake", "cuisine", "eat"],
    "📚 Education":           ["education", "student", "university", "college", "study",
                                "learning", "research", "academic", "knowledge"],
    "💰 Finance / Crypto":    ["finance", "investing", "stock", "crypto", "bitcoin",
                                "trading", "mutual fund", "nifty", "defi", "blockchain"],
    "🏛️ Philosophy / Motivation": ["vici", "vidi", "veni", "stoic", "stoicism", "philosophy",
                                "mindset", "ambition", "conquer", "discipline", "caesar", "latin"],
    "🌍 Social Causes":       ["activism", "ngo", "social", "environment", "volunteer",
                                "awareness", "rights", "sustainability"],
}


def _rule_based_interests(
    bio: str,
    captions: list[str],
    hashtags: list[str],
    celebrity_names: list[str],
    extra_texts: list[str] | None = None,
) -> list[str]:
    """Returns list of matched interest category labels via keyword scan."""
    extras = extra_texts or []
    combined_text = " ".join([
        bio.lower(),
        " ".join(captions).lower(),
        " ".join(hashtags).lower(),
        " ".join(celebrity_names).lower(),
        " ".join(extras).lower(),
    ])
    matches: list[str] = []
    for category, keywords in _INTEREST_KEYWORDS.items():
        if any(kw in combined_text for kw in keywords):
            matches.append(category)
    return matches


async def _gemini_synthesise(
    username: str,
    bio: str,
    celebrity_summary: str,
    captions_sample: list[str],
    hashtags: list[str],
    rule_based: list[str],
    tagged_events: list[str] | None = None,
    frequent_collaborators: list[str] | None = None,
    comments_sample: list[str] | None = None,
    highlights_titles: list[str] | None = None,
) -> str | None:
    """Calls Gemini Flash Lite to synthesise a comprehensive interest profile."""
    api_key = key_manager.get_key("chat")
    if not api_key:
        return None

    events_str = ", ".join(tagged_events) if tagged_events else "None detected"
    collabs_str = ", ".join(f"@{c}" for c in (frequent_collaborators or [])) if frequent_collaborators else "None detected"
    comments_str = "; ".join(comments_sample[:5]) if comments_sample else "N/A"
    highlights_str = ", ".join(f'"{h}"' for h in (highlights_titles or [])) if highlights_titles else "None published"

    prompt = f"""You are an OSINT intelligence analyst. Based on the following public Instagram data for @{username}, write a concise, evidence-grounded interest profile.

**Bio:** {bio or 'N/A'}
**Celebrity/Influencer accounts they follow:** {celebrity_summary or 'None detected'}
**Story Highlights Titles:** {highlights_str}
**Recent post captions (sample):** {'; '.join(captions_sample[:5]) or 'N/A'}
**Hashtags used:** {', '.join(hashtags[:20]) or 'N/A'}
**Tagged Events/Activities:** {events_str}
**Frequent Collaborators/Taggers:** {collabs_str}
**Comments Discussion Snippets:** {comments_str}
**Rule-based interest signals:** {', '.join(rule_based) or 'None'}

Write a 3-5 sentence intelligence-grade interest summary:
- What are their primary interests?
- What communities do they likely belong to?
- Any notable personality traits from these signals?
- Keep it factual and grounded in the data provided. No speculation beyond the evidence.
"""

    for model in ["gemini-2.5-flash", "gemini-flash-latest", "gemini-2.5-flash-lite"]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(url, json={
                    "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.3, "maxOutputTokens": 512},
                })
            if resp.status_code == 200:
                data = resp.json()
                parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])
                text = parts[0].get("text", "").strip()
                if text:
                    return text
        except Exception as exc:
            logger.debug(f"Gemini synthesis error ({model}): {exc}")
    return None


async def build_interest_profile(
    username: str,
    bio: str = "",
    following_list: list[dict[str, Any]] | None = None,
    recent_captions: list[str] | None = None,
    hashtags: list[str] | None = None,
    bio_entities: list[dict[str, Any]] | None = None,
    tagged_events: list[str] | None = None,
    tagged_captions: list[str] | None = None,
    comments_sample: list[str] | None = None,
    frequent_collaborators: list[str] | None = None,
    highlights_titles: list[str] | None = None,
    highlights_interests: list[str] | None = None,
    follower_count: int | None = None,
    following_count: int | None = None,
) -> dict[str, Any]:
    """
    Main entry point. Returns a full interest profile dict:
    {
        "username": str,
        "interests": [str],          # rule-based categories
        "ai_summary": str | None,    # Gemini synthesis
        "celebrity_connections": int,
        "top_celebrities": [str],
        "confidence": str,           # low / medium / high
        "markdown": str,             # UI-ready markdown card
    }
    """
    from app.core.celebrity_detector import classify_following_list

    following = following_list or []
    captions = recent_captions or []
    tags = hashtags or []
    entities = bio_entities or []
    events = tagged_events or []
    t_captions = tagged_captions or []
    cmts = comments_sample or []
    collabs = frequent_collaborators or []
    h_titles = list(highlights_titles or [])
    h_interests = list(highlights_interests or [])

    # Classify any highlight titles using country flags, emojis, and lifestyle keywords
    try:
        from app.core.instagram_highlights_extractor import classify_highlight_title
        for ht in h_titles:
            for cat in classify_highlight_title(ht):
                if cat not in h_interests:
                    h_interests.append(cat)
    except Exception:
        pass

    # Classify social graph
    graph = classify_following_list(following)
    celebrity_names = [c["username"] for c in graph.get("celebrities", [])]
    top_celebs = celebrity_names[:10]
    celeb_summary = ", ".join(f"@{c}" for c in top_celebs)

    # Extra text signals from tagged captions, events, comments, story highlights, and following accounts
    following_texts = [f"{f.get('username', '')} {f.get('full_name', '')}" for f in following if isinstance(f, dict)]
    extra_texts = events + t_captions + cmts + collabs + h_titles + h_interests + following_texts

    # Rule-based interests
    all_hashtag_text = tags + [ent["value"] for ent in entities if ent.get("type") == "hashtag"]
    rule_interests = _rule_based_interests(bio, captions, all_hashtag_text, celebrity_names, extra_texts=extra_texts)

    # Merge any high-confidence interests directly inferred from highlight titles
    for hi in h_interests:
        if hi not in rule_interests:
            rule_interests.append(hi)

    # Merge following graph categories
    for cat in graph.get("top_categories", []):
        if cat not in rule_interests:
            rule_interests.append(cat)

    # Behavioral archetype from following ratio
    flw_cnt = following_count or 0
    if flw_cnt >= 200 and "📱 Active Content & Community Consumer" not in rule_interests:
        rule_interests.append("📱 Active Content & Community Consumer")

    # Gemini synthesis
    ai_summary = await _gemini_synthesise(
        username=username,
        bio=bio,
        celebrity_summary=celeb_summary,
        captions_sample=captions,
        hashtags=tags,
        rule_based=rule_interests,
        tagged_events=events,
        frequent_collaborators=collabs,
        comments_sample=cmts,
        highlights_titles=h_titles,
    )

    # Confidence scoring
    signals = sum([
        bool(bio),
        bool(captions),
        bool(following),
        bool(tags),
        bool(entities),
        bool(events or t_captions),
        bool(cmts),
        bool(h_titles),
    ])
    confidence = "high" if signals >= 4 else "medium" if signals >= 2 else "low"

    # Build markdown card
    lines = [f"### 🧠 Interest Profile: `@{username}`\n"]

    if rule_interests:
        lines.append("**🎯 Detected Interest Clusters:**")
        for interest in rule_interests:
            lines.append(f"- {interest}")
        lines.append("")

    cat_dist = graph.get("category_distribution", {})
    if cat_dist:
        lines.append("**📊 Following Category Breakdown:**")
        for cat_name, cnt in sorted(cat_dist.items(), key=lambda x: x[1], reverse=True):
            lines.append(f"- **{cat_name}**: `{cnt}` accounts")
        lines.append("")

    if h_titles:
        lines.append(f"**🌟 Story Highlights:** {', '.join(f'\"{h}\"' for h in h_titles[:6])}\n")

    if events:
        lines.append(f"**🏷️ Tagged Events & Context:** {', '.join(events[:6])}\n")

    if collabs:
        lines.append(f"**👥 Close Collaborators & Circle:** {', '.join(f'`@{c}`' for c in collabs[:6])}\n")

    if top_celebs:
        lines.append(f"**🌟 Notable Celebrity/Influencer Follows ({len(graph['celebrities'])} total):**")
        for c in graph["celebrities"][:8]:
            fc_str = f"{c['follower_count']:,}" if c.get("follower_count") else ""
            lines.append(f"- {c['label']} `@{c['username']}` {fc_str}")
        lines.append("")

    if graph.get("brands"):
        brand_names = [f"`@{b['username']}`" for b in graph["brands"][:8]]
        lines.append(f"**🏢 Brand Affiliations:** {', '.join(brand_names)}\n")

    if ai_summary:
        lines.append("**🤖 AI Intelligence Synthesis:**")
        lines.append(f"> {ai_summary.replace(chr(10), ' ')}\n")
    elif rule_interests:
        lines.append(f"*Based on {signals}/7 available data signals — confidence: **{confidence}**.*\n")

    lines.append(f"*Confidence Level: **{confidence.upper()}** | Signals used: {signals}/7*")

    return {
        "username": username,
        "interests": rule_interests,
        "top_interests": rule_interests,
        "ai_summary": ai_summary,
        "celebrity_connections": len(graph["celebrities"]),
        "top_celebrities": top_celebs,
        "brands": [b["username"] for b in graph.get("brands", [])],
        "category_distribution": cat_dist,
        "graph_classification": graph,
        "confidence": confidence,
        "markdown": "\n".join(lines),
    }
