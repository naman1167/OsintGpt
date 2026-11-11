"""
Multi-Target Cross-Correlation & Proximity Engine for OsintGpt.

Correlates two distinct targets (e.g. Target A and Target B) to discover:
- Mutual co-tagged companions and shared social circles.
- Common visited cities, geographic landmarks, and event overlaps.
- Direct interaction links (tagging, comment mentions).
- Mathematical Correlation Strength Score (0-100%).
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


def correlate_two_targets(
    target_a_handle: str,
    target_b_handle: str,
    data_a: dict[str, Any] | None = None,
    data_b: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Computes cross-entity correlation metrics between Target A and Target B.
    """
    clean_a = target_a_handle.strip().lstrip("@").lower()
    clean_b = target_b_handle.strip().lstrip("@").lower()

    data_a = data_a or {}
    data_b = data_b or {}

    # ── 1. Companions & Mutual Friends Extraction ────────────────────────────
    def _extract_companions(data: dict[str, Any]) -> set[str]:
        comps = set()
        # From chrono timeline
        for c in (data.get("chrono_timeline") or {}).get("tagged_companions", []):
            u = c.get("username")
            if u:
                comps.add(u.strip().lstrip("@").lower())
        # From raw posts
        for p in (data.get("chrono_timeline") or {}).get("posts", []):
            for u in p.get("tagged_users", []):
                comps.add(u.strip().lstrip("@").lower())
        # From engagement network
        for node in (data.get("engagement") or {}).get("network_graph", {}).get("nodes", []):
            nid = node.get("id", "")
            if nid and nid.lower() not in (clean_a, clean_b):
                comps.add(nid.strip().lstrip("@").lower())
        return comps

    comps_a = _extract_companions(data_a)
    comps_b = _extract_companions(data_b)

    mutual_companions = sorted(list(comps_a.intersection(comps_b)))

    # ── 2. Location Overlaps ──────────────────────────────────────────────────
    def _extract_locations(data: dict[str, Any]) -> set[str]:
        locs = set()
        for loc in (data.get("chrono_timeline") or {}).get("location_history", []):
            name = loc.get("location") or ""
            if name and len(name) > 2:
                locs.add(name.strip().title())
        for m in (data.get("chrono_timeline") or {}).get("map_markers", []):
            name = m.get("location_name") or ""
            if name and len(name) > 2:
                locs.add(name.strip().title())
        return locs

    locs_a = _extract_locations(data_a)
    locs_b = _extract_locations(data_b)

    # Fuzzy match or exact match on cities
    mutual_locations = []
    for la in locs_a:
        for lb in locs_b:
            if la.lower() in lb.lower() or lb.lower() in la.lower():
                mutual_locations.append(la)
                break
    mutual_locations = sorted(list(dict.fromkeys(mutual_locations)))

    # ── 3. Direct Engagement Links ───────────────────────────────────────────
    direct_a_tags_b = clean_b in comps_a
    direct_b_tags_a = clean_a in comps_b

    # Check comments or mentions
    direct_mentions = direct_a_tags_b or direct_b_tags_a

    # ── 4. Correlation Strength Score (0 - 100) ──────────────────────────────
    score = 0
    factors = []

    if direct_a_tags_b:
        score += 35
        factors.append(f"@{clean_a} directly tagged @{clean_b} (+35%)")
    if direct_b_tags_a:
        score += 35
        factors.append(f"@{clean_b} directly tagged @{clean_a} (+35%)")

    if mutual_companions:
        comp_points = min(30, len(mutual_companions) * 10)
        score += comp_points
        factors.append(f"{len(mutual_companions)} mutual companion(s) ({', '.join(f'@{c}' for c in mutual_companions[:3])}) (+{comp_points}%)")

    if mutual_locations:
        loc_points = min(25, len(mutual_locations) * 12)
        score += loc_points
        factors.append(f"{len(mutual_locations)} shared visited location(s) ({', '.join(mutual_locations[:2])}) (+{loc_points}%)")

    score = min(100, max(5, score))

    # Confidence classification
    if score >= 70:
        verdict = "HIGH CORRELATION (DIRECT SOCIAL OR FIELD LINK)"
        confidence_badge = "HIGH"
    elif score >= 40:
        verdict = "MODERATE CORRELATION (SHARED NETWORK OR VENUE)"
        confidence_badge = "MEDIUM"
    else:
        verdict = "LOW PROBABILITY / AWAITING FURTHER CLUES"
        confidence_badge = "LOW"

    # Markdown brief
    lines = [
        f"### 👥 Cross-Target Correlation: `@{clean_a}` ⟷ `@{clean_b}`\n",
        f"**Correlation Strength:** `{score}%` ({confidence_badge})\n",
        f"> **Verdict:** {verdict}\n",
    ]

    if factors:
        lines.append("**Correlation Indicators:**")
        for f in factors:
            lines.append(f"- 🔗 {f}")
        lines.append("")

    if mutual_companions:
        lines.append(f"**Mutual Companions ({len(mutual_companions)}):**")
        for mc in mutual_companions[:6]:
            lines.append(f"- 👤 [@{mc}](https://www.instagram.com/{mc}/)")
        lines.append("")

    if mutual_locations:
        lines.append(f"**Shared Visited Locations ({len(mutual_locations)}):**")
        for ml in mutual_locations[:5]:
            lines.append(f"- 📍 **{ml}**")
        lines.append("")

    return {
        "target_a": clean_a,
        "target_b": clean_b,
        "correlation_score": score,
        "confidence": confidence_badge,
        "verdict": verdict,
        "direct_link": direct_mentions,
        "mutual_companions": mutual_companions,
        "mutual_locations": mutual_locations,
        "factors": factors,
        "markdown": "\n".join(lines),
    }
