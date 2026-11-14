"""
AI Handle Mutation & Evolution Engine for OsintGpt.

Generates realistic psychological and structural username mutations from root handles,
names, and investigative clues, then concurrently sweeps across 10+ social platforms.
"""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Any

import httpx

logger = logging.getLogger(__name__)

_SAFE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

# Major social / dev platforms for mutation sweeping
MUTATION_PROBE_PLATFORMS: list[dict[str, Any]] = [
    {
        "name": "GitHub",
        "icon": "🐙",
        "category": "developer",
        "url": "https://github.com/{u}",
        "check_url": "https://api.github.com/users/{u}",
        "type": "api",
    },
    {
        "name": "Reddit",
        "icon": "🤖",
        "category": "social",
        "url": "https://www.reddit.com/user/{u}",
        "check_url": "https://www.reddit.com/user/{u}/about.json",
        "type": "json_sub",
    },
    {
        "name": "Telegram",
        "icon": "✈️",
        "category": "messaging",
        "url": "https://t.me/{u}",
        "check_url": "https://t.me/{u}",
        "type": "telegram_html",
    },
    {
        "name": "X / Twitter",
        "icon": "🐦",
        "category": "social",
        "url": "https://x.com/{u}",
        "check_url": "https://x.com/{u}",
        "type": "status_code",
    },
    {
        "name": "YouTube",
        "icon": "▶️",
        "category": "media",
        "url": "https://www.youtube.com/@{u}",
        "check_url": "https://www.youtube.com/@{u}",
        "type": "youtube_html",
    },
    {
        "name": "HackerNews",
        "icon": "🟧",
        "category": "developer",
        "url": "https://news.ycombinator.com/user?id={u}",
        "check_url": "https://hacker-news.firebaseio.com/v0/user/{u}.json",
        "type": "hn_api",
    },
    {
        "name": "Gravatar",
        "icon": "👤",
        "category": "identity",
        "url": "https://en.gravatar.com/{u}",
        "check_url": "https://en.gravatar.com/{u}.json",
        "type": "gravatar_api",
    },
    {
        "name": "Steam",
        "icon": "🎮",
        "category": "gaming",
        "url": "https://steamcommunity.com/id/{u}",
        "check_url": "https://steamcommunity.com/id/{u}",
        "type": "steam_html",
    },
    {
        "name": "Pinterest",
        "icon": "📌",
        "category": "social",
        "url": "https://www.pinterest.com/{u}/",
        "check_url": "https://www.pinterest.com/{u}/",
        "type": "status_code",
    },
]


def generate_handle_mutations(
    base_handle: str,
    full_name: str | None = None,
    known_hints: list[str] | None = None,
) -> list[dict[str, Any]]:
    """
    Generates a prioritized list of psychological & technical username mutations.
    Each mutation includes the candidate string, mutation strategy, and distance/confidence score.
    """
    clean_un = base_handle.strip().lstrip("@").lower()
    fn = ""
    ln = ""

    if full_name:
        parts = [p.lower() for p in re.sub(r"[^a-zA-Z\s]", "", full_name).split() if p]
        if parts:
            fn = parts[0]
            ln = parts[-1] if len(parts) > 1 else ""

    # Extract any numbers from the base handle or known hints (e.g. 1167, 7, 07, 123)
    clue_numbers: list[str] = []
    found_nums = re.findall(r"\d+", clean_un)
    clue_numbers.extend(found_nums)
    if known_hints:
        for kh in known_hints:
            nums = re.findall(r"\d+", kh)
            clue_numbers.extend(nums)
    # Deduplicate numbers
    clue_numbers = list(dict.fromkeys([n for n in clue_numbers if len(n) <= 6]))

    mutations: list[dict[str, Any]] = []

    def add_mut(handle: str, strategy: str, confidence: int):
        h = handle.strip().lower()
        # Must be valid username format (3-30 chars, alphanumeric + . + _)
        if len(h) >= 3 and len(h) <= 30 and re.match(r"^[a-zA-Z0-9_\.]+$", h):
            if not any(m["handle"] == h for m in mutations):
                mutations.append({
                    "handle": h,
                    "strategy": strategy,
                    "confidence": confidence,
                })

    # 1. Base reductions (remove repeated trailing letters, e.g. target_user_999 -> target_user)
    trimmed_trailing = re.sub(r"(.)\1{2,}$", r"\1", clean_un)
    if trimmed_trailing != clean_un:
        add_mut(trimmed_trailing, "Stripped Trailing Repeated Characters", 95)

    trimmed_double = re.sub(r"(.)\1+$", r"\1", clean_un)
    if trimmed_double != clean_un and trimmed_double != trimmed_trailing:
        add_mut(trimmed_double, "Single Character Reduction", 90)

    # 2. Name-based combinations & delimiters
    if fn and ln:
        add_mut(f"{fn}{ln}", "Direct Full Name Concatenation", 92)
        add_mut(f"{fn}.{ln}", "Dot Delimited Full Name", 90)
        add_mut(f"{fn}_{ln}", "Underscore Delimited Full Name", 88)
        add_mut(f"{fn[0]}{ln}", "Initial + Last Name", 85)
        add_mut(f"{fn[0]}.{ln}", "Initial Dot Last Name", 82)
        add_mut(f"{fn}_{ln[0]}", "First Name + Initial", 80)
        add_mut(f"{ln}{fn}", "Reverse Name Structure", 78)

    # 3. Handle with common prefixes
    base_core = trimmed_trailing or clean_un
    add_mut(f"real_{base_core}", "Verified 'real_' Prefix", 85)
    add_mut(f"the_{base_core}", "Definitive 'the_' Prefix", 82)
    add_mut(f"iam_{base_core}", "Identity 'iam_' Prefix", 80)
    add_mut(f"its_{base_core}", "Colloquial 'its_' Prefix", 80)

    # 4. Handle with developer / professional suffixes
    add_mut(f"{base_core}_dev", "Developer '_dev' Suffix", 85)
    add_mut(f"{base_core}_official", "Official '_official' Suffix", 82)
    add_mut(f"{base_core}_real", "Authentic '_real' Suffix", 80)

    # 5. Clue number integration (e.g. 1167, 07, 1)
    if clue_numbers:
        for num in clue_numbers[:3]:
            add_mut(f"{base_core}{num}", f"Investigative Number Append ({num})", 88)
            add_mut(f"{base_core}_{num}", f"Underscore Number Append ({num})", 85)
            if fn and ln:
                add_mut(f"{fn}{ln}{num}", f"Full Name + Known Number ({num})", 88)

    # 6. Standard digit fallbacks
    add_mut(f"{base_core}1", "Single Digit Sequence (1)", 75)
    add_mut(f"{base_core}01", "Two Digit Sequence (01)", 72)
    add_mut(f"{base_core}07", "Common Suffix (07)", 70)

    # Sort mutations by confidence
    mutations.sort(key=lambda x: x["confidence"], reverse=True)
    return mutations[:20]


async def _probe_mutation_on_platform(
    client: httpx.AsyncClient,
    platform: dict[str, Any],
    handle: str,
) -> dict[str, Any] | None:
    """Probes a mutated handle against a platform. Returns match dictionary if found."""
    name = platform["name"]
    target_url = platform["url"].format(u=handle)
    check_url = platform["check_url"].format(u=handle)
    p_type = platform["type"]

    try:
        resp = await client.get(check_url, timeout=5.0)

        if p_type == "api":  # GitHub
            if resp.status_code == 200:
                data = resp.json()
                if data.get("id"):
                    bio = data.get("bio") or ""
                    repos = data.get("public_repos", 0)
                    avatar = data.get("avatar_url") or ""
                    return {
                        "platform": name,
                        "icon": platform["icon"],
                        "handle": handle,
                        "url": target_url,
                        "avatar_url": avatar,
                        "snippet": f"{repos} repos" + (f" | {bio[:60]}" if bio else ""),
                    }

        elif p_type == "json_sub":  # Reddit
            if resp.status_code == 200:
                data = resp.json()
                if "data" in data and not data.get("error"):
                    karma = data.get("data", {}).get("total_karma", 0)
                    icon = data.get("data", {}).get("icon_img", "")
                    return {
                        "platform": name,
                        "icon": platform["icon"],
                        "handle": handle,
                        "url": target_url,
                        "avatar_url": icon,
                        "snippet": f"{karma} karma on Reddit",
                    }

        elif p_type == "hn_api":  # HackerNews
            if resp.status_code == 200 and resp.text.strip() != "null":
                data = resp.json()
                if isinstance(data, dict) and data.get("id"):
                    return {
                        "platform": name,
                        "icon": platform["icon"],
                        "handle": handle,
                        "url": target_url,
                        "avatar_url": "",
                        "snippet": f"Karma: {data.get('karma', 0)}",
                    }

        elif p_type == "gravatar_api":
            if resp.status_code == 200:
                data = resp.json()
                if data.get("entry"):
                    entry = data["entry"][0]
                    thumb = entry.get("thumbnailUrl") or ""
                    return {
                        "platform": name,
                        "icon": platform["icon"],
                        "handle": handle,
                        "url": target_url,
                        "avatar_url": thumb,
                        "snippet": "Verified Gravatar identity profile",
                    }

        elif p_type == "telegram_html":
            if resp.status_code == 200:
                text = resp.text
                if "tgme_page_title" in text and "extra_action" not in text:
                    # Parse avatar if present
                    m_img = re.search(r'class="tgme_page_photo_image"\s+src="([^"]+)"', text)
                    avatar = m_img.group(1) if m_img else ""
                    return {
                        "platform": name,
                        "icon": platform["icon"],
                        "handle": handle,
                        "url": target_url,
                        "avatar_url": avatar,
                        "snippet": "Active Telegram public channel/profile",
                    }

        elif p_type == "youtube_html":
            if resp.status_code == 200 and "channel" in resp.text.lower() and "404" not in resp.text:
                return {
                    "platform": name,
                    "icon": platform["icon"],
                    "handle": handle,
                    "url": target_url,
                    "avatar_url": "",
                    "snippet": "YouTube creator handle detected",
                }

        elif p_type == "steam_html":
            if resp.status_code == 200 and "The specified profile could not be found" not in resp.text:
                return {
                    "platform": name,
                    "icon": platform["icon"],
                    "handle": handle,
                    "url": target_url,
                    "avatar_url": "",
                    "snippet": "Steam community gamer identity",
                }

        elif p_type == "status_code":
            if resp.status_code == 200:
                return {
                    "platform": name,
                    "icon": platform["icon"],
                    "handle": handle,
                    "url": target_url,
                    "avatar_url": "",
                    "snippet": f"Public profile registered on {name}",
                }

    except Exception as exc:
        logger.debug(f"[mutation_engine] Probe error for {handle} on {name}: {exc}")

    return None


async def sweep_handle_mutations(
    base_handle: str,
    full_name: str | None = None,
    known_hints: list[str] | None = None,
    max_mutations_to_sweep: int = 6,
) -> dict[str, Any]:
    """
    Generates mutations and executes concurrent sweeps across top variants.
    Returns structured discoveries, active counts, and publication markdown.
    """
    clean_un = base_handle.strip().lstrip("@").lower()
    all_mutations = generate_handle_mutations(clean_un, full_name, known_hints)
    top_candidates = all_mutations[:max_mutations_to_sweep]

    discovered_matches: list[dict[str, Any]] = []

    sem = asyncio.Semaphore(4)

    async with httpx.AsyncClient(headers=_SAFE_HEADERS, follow_redirects=True, timeout=6.0) as client:
        async def _run_probe(p: dict[str, Any], mut: dict[str, Any]):
            async with sem:
                match = await _probe_mutation_on_platform(client, p, mut["handle"])
                if match:
                    match["mutation_strategy"] = mut["strategy"]
                    match["confidence"] = mut["confidence"]
                    discovered_matches.append(match)

        tasks = []
        for mut in top_candidates:
            for p in MUTATION_PROBE_PLATFORMS:
                tasks.append(_run_probe(p, mut))

        await asyncio.gather(*tasks, return_exceptions=True)

    # Sort matches by confidence
    discovered_matches.sort(key=lambda x: x.get("confidence", 0), reverse=True)

    # ── Markdown Presentation ──
    md = (
        f"### 🔀 AI Handle Mutation & Cross-Platform Evolution\n\n"
        f"**Root Target Handle:** `@{clean_un}`"
    )
    if full_name:
        md += f" | **Target Name:** `{full_name}`"
    md += f"\n**Synthesized Variants:** {len(all_mutations)} patterns | **Discovered Alternate Accounts:** **{len(discovered_matches)}**\n\n"

    if discovered_matches:
        md += (
            f"| Platform | Mutated Handle | Strategy / Rationale | Profile Lead |\n"
            f"|---|---|---|---|\n"
        )
        for m in discovered_matches:
            md += (
                f"| {m['icon']} **{m['platform']}** | `@{m['handle']}` | {m['mutation_strategy']} "
                f"| [Open Profile]({m['url']}) |\n"
            )
        md += "\n> 💡 **Investigative Tip:** These alternate accounts often reveal hidden hobbies, developer repositories, or alternate email hints!"
    else:
        md += (
            f"> ℹ️ *Scan Notice:* No immediate public accounts discovered for the top {len(top_candidates)} mutations "
            f"on standard major registries. Target may use private or customized alias structures.\n\n"
        )

    # Mutation candidates summary table
    md += f"\n\n#### 🎯 Generated Mutation Patterns Evaluated:\n"
    for idx, c in enumerate(all_mutations[:8], 1):
        md += f"{idx}. `@{c['handle']}` — *{c['strategy']}* ({c['confidence']}% score)\n"

    return {
        "tool": "hunt_handle_mutations",
        "status": "success",
        "root_handle": clean_un,
        "full_name": full_name,
        "mutations_evaluated": all_mutations,
        "swept_mutations": [m["handle"] for m in top_candidates],
        "discovered_matches": discovered_matches,
        "match_count": len(discovered_matches),
        "markdown": md,
    }
