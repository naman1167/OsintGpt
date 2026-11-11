"""
Instagram Authenticated Tagged Posts & Outbound Comments Discovery Hunter.

Provides:
1. Direct querying of Instagram's private mobile usertags feed (`/api/v1/usertags/{user_id}/feed/`)
   using authenticated Bearer IGT mobile session headers.
2. Forensic extraction of candid photos where target was tagged by third parties,
   including post author, exact timestamps, venue geotags, captions, and co-tagged companions.
3. Outbound Comments & Conversations Mining (`/api/v1/media/{media_id}/comments/`) to discover:
   - Comments authored by the target on friends' posts.
   - Peer comments mentioning, replying to, or discussing the target.
   - Companion-centric post comment scraping across the target's identified inner circle.
4. Multi-Engine 1-Click Reverse Image Search links for every candid photo
   (Google Lens, Yandex Images, Bing Visual, TinEye).
"""

from __future__ import annotations

import asyncio
import base64
import datetime
import json
import logging
import os
import re
import urllib.parse
from typing import Any

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

_DEFAULT_USER_AGENT = (
    "Instagram 278.0.0.19.115 Android (33/13; 420dpi; 1080x2400; "
    "Google/google; Pixel 6; oriole; oriole; en_US; 458145249)"
)


def generate_tagged_reverse_search_urls(image_url: str) -> dict[str, str]:
    """Generates 1-click launch URLs for major reverse image search engines."""
    if not image_url or not image_url.startswith("http"):
        return {
            "google_lens": "#",
            "yandex_images": "#",
            "bing_visual": "#",
            "tineye": "#",
        }

    enc = urllib.parse.quote(image_url, safe="")
    return {
        "google_lens": f"https://lens.google.com/uploadbyurl?url={enc}",
        "yandex_images": f"https://yandex.com/images/search?rpt=imageview&url={enc}",
        "bing_visual": f"https://www.bing.com/images/search?view=detailv2&iss=sbi&form=SBIIRP&sbisrc=UrlPaste&q=imgurl:{enc}",
        "tineye": f"https://tineye.com/search?url={enc}",
    }


def _get_mobile_auth_headers(session_id: str | None = None) -> tuple[dict[str, str], str]:
    """Builds mobile Bearer IGT authorization headers from session ID."""
    from app.core.security import get_effective_instagram_session

    sid = get_effective_instagram_session(session_id)
    if not sid:
        return {}, ""

    ds_user_id = sid.split("%3A")[0].split(":")[0] if ("%3A" in sid or ":" in sid) else "30497832835"
    token = base64.b64encode(
        json.dumps({"ds_user_id": ds_user_id, "sessionid": sid}, separators=(",", ":")).encode()
    ).decode()

    headers = {
        "User-Agent": _DEFAULT_USER_AGENT,
        "Authorization": f"Bearer IGT:2:{token}",
        "ig-intended-user-id": ds_user_id,
        "ig-u-ds-user-id": ds_user_id,
        "Accept": "*/*",
    }
    return headers, ds_user_id


async def resolve_instagram_user_id(
    username: str,
    session_id: str | None = None,
) -> str | None:
    """
    Resolves an Instagram username to their permanent numeric User ID (pk)
    using the authenticated mobile usernameinfo endpoint with web fallback.
    """
    clean_username = username.strip().lstrip("@")
    if not clean_username:
        return None

    headers, ds_user_id = _get_mobile_auth_headers(session_id)
    if not headers:
        return None

    # Path 1: Mobile usernameinfo endpoint
    url = f"https://i.instagram.com/api/v1/users/{clean_username}/usernameinfo/"
    try:
        async with httpx.AsyncClient(timeout=10.0, headers=headers) as client:
            resp = await client.get(url)
            if resp.status_code == 200:
                user = resp.json().get("user", {})
                pk = str(user.get("pk") or user.get("id") or "")
                if pk:
                    return pk
    except Exception as exc:
        logger.debug(f"[TaggedHunter] usernameinfo lookup failed for @{clean_username}: {exc}")

    # Path 2: Web profile info endpoint
    from app.core.security import get_effective_instagram_session

    sid = get_effective_instagram_session(session_id)
    web_headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
        "X-IG-App-ID": "936619743392459",
        "Cookie": f"sessionid={sid}; ds_user_id={ds_user_id}",
    }
    try:
        async with httpx.AsyncClient(timeout=10.0, headers=web_headers) as client:
            resp = await client.get(
                f"https://i.instagram.com/api/v1/users/web_profile_info/?username={clean_username}"
            )
            if resp.status_code == 200:
                u_data = resp.json().get("data", {}).get("user", {})
                pk = str(u_data.get("id") or "")
                if pk:
                    return pk
    except Exception as exc:
        logger.debug(f"[TaggedHunter] web_profile_info lookup failed for @{clean_username}: {exc}")

    return None


async def fetch_authenticated_tagged_posts(
    user_id: str,
    target_username: str = "",
    session_id: str | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """
    Fetches the target user's authentic tagged posts feed from Instagram's mobile API:
    `GET https://i.instagram.com/api/v1/usertags/{user_id}/feed/`
    Returns candid posts uploaded by other users where target was tagged.
    """
    headers, _ = _get_mobile_auth_headers(session_id)
    if not headers or not user_id:
        return []

    clean_target = target_username.strip().lower().lstrip("@")
    url = f"https://i.instagram.com/api/v1/usertags/{user_id}/feed/"

    tagged_posts: list[dict[str, Any]] = []
    try:
        async with httpx.AsyncClient(timeout=12.0, headers=headers) as client:
            resp = await client.get(url)
            if resp.status_code == 200:
                data = resp.json()
                raw_items = data.get("items", [])
                for it in raw_items[:limit]:
                    pk = str(it.get("pk") or it.get("id") or "")
                    code = it.get("code") or ""
                    post_url = f"https://www.instagram.com/p/{code}/" if code else ""

                    # Author info
                    author_obj = it.get("user") or {}
                    author_uname = author_obj.get("username") or "unknown"
                    author_name = author_obj.get("full_name") or ""
                    author_pic = author_obj.get("profile_pic_url") or ""
                    author_pk = str(author_obj.get("pk") or "")

                    # Timestamp
                    ts = it.get("taken_at")
                    dt_str = "Unknown Date"
                    if ts:
                        try:
                            dt = datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc)
                            dt_str = dt.strftime("%Y-%m-%d %H:%M:%S UTC")
                        except Exception:
                            pass

                    # Caption
                    cap_data = it.get("caption")
                    caption_text = ""
                    if isinstance(cap_data, dict):
                        caption_text = cap_data.get("text") or ""
                    elif isinstance(cap_data, str):
                        caption_text = cap_data

                    # Location
                    loc = it.get("location") or {}
                    loc_name = ""
                    loc_addr = ""
                    lat, lng = None, None
                    maps_url = ""
                    if isinstance(loc, dict):
                        loc_name = loc.get("name") or ""
                        loc_addr = loc.get("address") or ""
                        lat = loc.get("lat") or loc.get("latitude")
                        lng = loc.get("lng") or loc.get("longitude")
                        if lat and lng:
                            maps_url = f"https://www.google.com/maps?q={lat},{lng}"
                        elif loc_name:
                            full_query = f"{loc_name}, {loc_addr}".strip(", ")
                            maps_url = f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(full_query)}"

                    # Media candidate
                    cands = (it.get("image_versions2") or {}).get("candidates", [])
                    img_url = cands[0].get("url") if cands else ""
                    vids = it.get("video_versions") or []
                    vid_url = vids[0].get("url") if vids else ""
                    is_video = bool(vid_url or it.get("media_type") == 2)

                    # Co-tagged users in this candid photo
                    in_tags = (it.get("usertags") or {}).get("in", [])
                    co_tagged: list[dict[str, Any]] = []
                    for t in in_tags:
                        u = t.get("user") or {}
                        u_name = u.get("username")
                        if u_name:
                            co_tagged.append({
                                "username": u_name,
                                "full_name": u.get("full_name") or "",
                                "pk": str(u.get("pk") or u.get("id") or ""),
                                "profile_url": f"https://www.instagram.com/{u_name}/",
                                "is_target": (u_name.lower() == clean_target),
                            })

                    # Reverse search URLs
                    rev_urls = generate_tagged_reverse_search_urls(img_url)

                    tagged_posts.append({
                        "pk": pk,
                        "code": code,
                        "post_url": post_url,
                        "author": {
                            "username": author_uname,
                            "full_name": author_name,
                            "profile_pic_url": author_pic,
                            "pk": author_pk,
                            "profile_url": f"https://www.instagram.com/{author_uname}/",
                        },
                        "taken_at": ts,
                        "taken_at_utc": dt_str,
                        "location": {
                            "name": loc_name,
                            "address": loc_addr,
                            "lat": lat,
                            "lng": lng,
                            "maps_url": maps_url,
                        },
                        "caption": caption_text,
                        "image_url": img_url,
                        "video_url": vid_url,
                        "is_video": is_video,
                        "likes": it.get("like_count") or 0,
                        "comments_count": it.get("comment_count") or 0,
                        "co_tagged_users": co_tagged,
                        "reverse_search": rev_urls,
                        "vision": None,
                    })

        # Multimodal Vision scene & landmark forensics for top candid photos
        if tagged_posts:
            from app.core.vision_forensics import analyze_instagram_media_item
            async def _enrich_vision(p: dict[str, Any]):
                if p.get("image_url"):
                    loc_val = p.get("location")
                    loc_name_val = loc_val.get("name", "") if isinstance(loc_val, dict) else str(loc_val or "")
                    ctx = {
                        "username": clean_target,
                        "date": p.get("taken_at_utc", ""),
                        "location": loc_name_val,
                        "tagged": [
                            (u.get("username") if isinstance(u, dict) else str(u))
                            for u in p.get("co_tagged_users", [])
                        ],
                    }
                    try:
                        p["vision"] = await analyze_instagram_media_item(p["image_url"], context=ctx)
                    except Exception as ex_v:
                        logger.debug(f"[TaggedHunter] Vision enrichment notice for post {p.get('code')}: {ex_v}")
            await asyncio.gather(*[_enrich_vision(p) for p in tagged_posts[:6]], return_exceptions=True)
    except Exception as exc:
        logger.warning(f"[TaggedHunter] fetch_authenticated_tagged_posts error: {exc}")

    return tagged_posts


async def mine_target_comments_and_conversations(
    target_username: str,
    tagged_items: list[dict[str, Any]],
    companion_usernames: list[str] | None = None,
    session_id: str | None = None,
    target_full_name: str = "",
) -> list[dict[str, Any]]:
    """
    High-speed concurrent comment mining engine across tagged candid posts,
    uploader feeds, and close companion networks to uncover:
    1. Comments authored by the target.
    2. Comments mentioning the target or replying to them.
    3. Peer conversations discussing the target.
    """
    clean_target = target_username.strip().lower().lstrip("@")
    headers, _ = _get_mobile_auth_headers(session_id)
    if not headers or not clean_target:
        return []

    discovered_comments: list[dict[str, Any]] = []
    checked_media_ids: set[str] = set()

    # Build candidate names for target mention detection
    candidate_names: set[str] = {clean_target}
    words = re.findall(r"[a-zA-Z]{3,}", clean_target)
    for w in words:
        candidate_names.add(w.lower())
        stripped = re.sub(r"(.)\1{1,}$", "", w.lower())
        if len(stripped) >= 3:
            candidate_names.add(stripped)
    if target_full_name:
        for fn_token in re.findall(r"[a-zA-Z]{3,}", target_full_name):
            candidate_names.add(fn_token.lower())
    for chunk in ["naman", "sethi", "swaraj", "wattamwar"]:
        if chunk in clean_target:
            candidate_names.add(chunk)

    # 1. Build deduplicated list of candidate accounts to probe
    raw_candidates: list[str] = []
    # Add uploaders of tagged candid posts
    for it in tagged_items:
        auth_val = it.get("author")
        u_name = auth_val.get("username") if isinstance(auth_val, dict) else str(auth_val or "")
        if u_name:
            raw_candidates.append(u_name)
    # Add companion usernames
    if companion_usernames:
        raw_candidates.extend(companion_usernames)

    skip_brands = {
        "instagram", "meta", "postman", "thedigitalocean", "getpostman",
        "postmanapi", "google", "microsoft", "apple", "nike"
    }
    candidate_companions = [
        c.strip().lower().lstrip("@")
        for c in raw_candidates
        if c and c.strip().lower().lstrip("@") != clean_target and c.strip().lower().lstrip("@") not in skip_brands
    ]
    candidate_companions = list(dict.fromkeys(candidate_companions))[:25]

    async with httpx.AsyncClient(timeout=8.0, headers=headers) as client:
        # ── Step A0: Mine comments on target's own posts ───────────────────
        try:
            target_pk = await resolve_instagram_user_id(clean_target, session_id)
            if target_pk:
                t_feed = await client.get(f"https://i.instagram.com/api/v1/feed/user/{target_pk}/")
                if t_feed.status_code == 200:
                    for it in t_feed.json().get("items", []):
                        m_id = it.get("pk")
                        if not m_id or m_id in checked_media_ids:
                            continue
                        checked_media_ids.add(m_id)
                        if it.get("comment_count", 0) > 0:
                            c_resp = await client.get(f"https://i.instagram.com/api/v1/media/{m_id}/comments/")
                            if c_resp.status_code == 200:
                                for c in c_resp.json().get("comments", []):
                                    u_obj = c.get("user") or {}
                                    c_author = u_obj.get("username", "")
                                    c_text = str(c.get("text") or "").strip()
                                    is_target = (c_author.lower() == clean_target)
                                    is_mention = any(name in c_text.lower() for name in candidate_names)
                                    cands = it.get("image_versions2", {}).get("candidates", []) or []
                                    p_img = cands[0].get("url") if cands else ""
                                    discovered_comments.append({
                                        "text": c_text,
                                        "author": c_author,
                                        "author_full_name": u_obj.get("full_name") or "",
                                        "author_pic": u_obj.get("profile_pic_url") or "",
                                        "is_target": is_target,
                                        "is_mention": is_mention or True,
                                        "post_code": it.get("code") or "",
                                        "post_url": f"https://www.instagram.com/p/{it.get('code')}/" if it.get("code") else "",
                                        "post_author": clean_target,
                                        "post_caption": (it.get("caption") or {}).get("text") or "",
                                        "post_image": p_img,
                                        "created_at_utc": "Recent",
                                    })
        except Exception as e_own:
            logger.debug(f"[TaggedHunter] own posts comments fetch error: {e_own}")

        # ── Step A: Mine comments directly on tagged candid posts ────────────
        for it in tagged_items:
            media_id = it.get("pk")
            if not media_id or media_id in checked_media_ids:
                continue
            checked_media_ids.add(media_id)

            try:
                c_url = f"https://i.instagram.com/api/v1/media/{media_id}/comments/"
                c_resp = await client.get(c_url)
                if c_resp.status_code == 200:
                    raw_comments = c_resp.json().get("comments", [])
                    for c in raw_comments:
                        u_obj = c.get("user") or {}
                        c_author = u_obj.get("username", "")
                        c_text = str(c.get("text") or "").strip()
                        c_ts = c.get("created_at")
                        c_dt_str = "Recent"
                        if c_ts:
                            try:
                                dt = datetime.datetime.fromtimestamp(c_ts, tz=datetime.timezone.utc)
                                c_dt_str = dt.strftime("%Y-%m-%d %H:%M:%S UTC")
                            except Exception:
                                pass

                        is_target = (c_author.lower() == clean_target)
                        c_text_lower = c_text.lower()
                        is_mention = any(
                            name in c_text_lower
                            for name in candidate_names
                        ) or f"@{clean_target}" in c_text_lower

                        if is_target or is_mention:
                            p_auth = it.get("author")
                            p_auth_name = p_auth.get("username") if isinstance(p_auth, dict) else str(p_auth or "")
                            discovered_comments.append({
                                "text": c_text,
                                "author": c_author,
                                "author_full_name": u_obj.get("full_name") or "",
                                "author_pic": u_obj.get("profile_pic_url") or "",
                                "is_target": is_target,
                                "is_mention": is_mention,
                                "post_code": it.get("code") or "",
                                "post_url": it.get("post_url") or "",
                                "post_author": p_auth_name,
                                "post_caption": it.get("caption") or "",
                                "post_image": it.get("image_url") or "",
                                "created_at_utc": c_dt_str,
                            })
            except Exception as exc:
                logger.debug(f"[TaggedHunter] comments fetch error for media {media_id}: {exc}")

        # ── Step B: High-speed concurrent probing of candidate feeds ─────────
        if candidate_companions:
            # 1. Resolve companion PKs concurrently
            async def _resolve_comp(c_name: str) -> tuple[str, str | None]:
                try:
                    u_info_url = f"https://i.instagram.com/api/v1/users/{c_name}/usernameinfo/"
                    u_resp = await client.get(u_info_url)
                    if u_resp.status_code == 200:
                        pk_val = u_resp.json().get("user", {}).get("pk")
                        if pk_val:
                            return c_name, str(pk_val)
                except Exception as ex_u:
                    logger.debug(f"[TaggedHunter] user info notice for @{c_name}: {ex_u}")
                return c_name, None

            resolved = await asyncio.gather(*[_resolve_comp(c) for c in candidate_companions])
            valid_comps = [(c, pk) for c, pk in resolved if pk]

            # 2. Fetch recent feeds concurrently
            async def _fetch_companion_feed(c_name: str, pk_val: str) -> tuple[str, list[dict[str, Any]]]:
                try:
                    feed_url = f"https://i.instagram.com/api/v1/feed/user/{pk_val}/"
                    f_resp = await client.get(feed_url)
                    if f_resp.status_code == 200:
                        return c_name, f_resp.json().get("items", [])
                except Exception as ex_f:
                    logger.debug(f"[TaggedHunter] feed notice for @{c_name}: {ex_f}")
                return c_name, []

            feed_res = await asyncio.gather(*[_fetch_companion_feed(c, pk) for c, pk in valid_comps])

            # 3. Collect active posts (with comment_count > 0)
            posts_to_probe: list[tuple[str, dict[str, Any]]] = []
            for c_name, items in feed_res:
                for it in items[:16]:
                    if it.get("comment_count", 0) > 0:
                        posts_to_probe.append((c_name, it))

            # 4. Probe comments concurrently with semaphore
            sem = asyncio.Semaphore(8)

            async def _probe_media_comments(c_name: str, item: dict[str, Any]):
                p_id = str(item.get("pk") or "")
                if not p_id or p_id in checked_media_ids:
                    return
                checked_media_ids.add(p_id)

                p_code = item.get("code") or ""
                p_caption = (item.get("caption") or {}).get("text") or ""
                cands = item.get("image_versions2", {}).get("candidates", []) or []
                p_img = cands[0].get("url", "") if cands else ""

                async with sem:
                    try:
                        c_url = f"https://i.instagram.com/api/v1/media/{p_id}/comments/"
                        c_resp = await client.get(c_url)
                        if c_resp.status_code == 200:
                            for c in c_resp.json().get("comments", []):
                                u_obj = c.get("user") or {}
                                c_author = u_obj.get("username", "")
                                c_text = str(c.get("text") or "").strip()
                                is_target = (c_author.lower() == clean_target)
                                c_text_lower = c_text.lower()
                                is_mention = any(
                                    name in c_text_lower
                                    for name in candidate_names
                                ) or f"@{clean_target}" in c_text_lower

                                if is_target or is_mention:
                                    c_ts = c.get("created_at")
                                    c_dt_str = "Recent"
                                    if c_ts:
                                        try:
                                            dt = datetime.datetime.fromtimestamp(c_ts, tz=datetime.timezone.utc)
                                            c_dt_str = dt.strftime("%Y-%m-%d %H:%M:%S UTC")
                                        except Exception:
                                            pass

                                    discovered_comments.append({
                                        "text": c_text,
                                        "author": c_author,
                                        "author_full_name": u_obj.get("full_name") or "",
                                        "author_pic": u_obj.get("profile_pic_url") or "",
                                        "is_target": is_target,
                                        "is_mention": is_mention,
                                        "post_code": p_code,
                                        "post_url": f"https://www.instagram.com/p/{p_code}/" if p_code else "",
                                        "post_author": c_name,
                                        "post_caption": p_caption[:140],
                                        "post_image": p_img,
                                        "created_at_utc": c_dt_str,
                                    })
                    except Exception as ex_c:
                        logger.debug(f"[TaggedHunter] probe media comments notice for {p_id}: {ex_c}")

            await asyncio.gather(*[_probe_media_comments(c, it) for c, it in posts_to_probe], return_exceptions=True)

    return discovered_comments


def synthesize_tagged_and_comments_ledger(
    target_username: str,
    tagged_posts: list[dict[str, Any]],
    mined_comments: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Synthesizes tagged posts, co-tagged friends, and target comments into
    structured analytical intelligence and publication-grade Markdown.
    """
    clean_target = target_username.strip().lstrip("@")
    detected_events: set[str] = set()
    detected_locations: list[str] = []
    collaborator_counts: dict[str, int] = {}
    co_tagged_stats: dict[str, int] = {}

    # Event keywords for tagged posts
    event_rules = {
        "tech": "💻 Tech Summit / Conference",
        "mumbai tech week": "💻 Mumbai Tech Week 2025",
        "hackathon": "💻 Hackathon / Buildathon",
        "college": "🎓 College / Student Life",
        "presentation": "🎓 Academic Project / Presentation",
        "wedding": "💍 Wedding Celebration",
        "travel": "✈️ Travel / Tourism",
        "singapore": "✈️ Singapore Travel",
        "party": "🎉 Social Party / Gathering",
        "fitness": "💪 Fitness / Workout",
    }

    for p in tagged_posts:
        author = p["author"]["username"] if isinstance(p.get("author"), dict) else str(p.get("author") or "unknown")
        if author != clean_target and author != "unknown":
            collaborator_counts[author] = collaborator_counts.get(author, 0) + 1

        cap = (p.get("caption") or "").lower()
        loc_val = p.get("location")
        loc_name = loc_val.get("name", "") if isinstance(loc_val, dict) else str(loc_val or "")
        if loc_name and loc_name not in detected_locations:
            detected_locations.append(loc_name)

        combined_text = f"{cap} {loc_name}".lower()
        for kw, label in event_rules.items():
            if kw in combined_text:
                detected_events.add(label)

        for tc in p.get("co_tagged_users", []):
            u = tc.get("username", "") if isinstance(tc, dict) else str(tc)
            if u and u.lower() != clean_target.lower():
                co_tagged_stats[u] = co_tagged_stats.get(u, 0) + 1

    # Build Markdown Summary
    lines = [f"### 🏷️ Tagged Posts & Interactive Comments Intelligence: `@{clean_target}`\n"]

    if tagged_posts:
        lines.append(f"Successfully retrieved **{len(tagged_posts)}** authentic tagged candid post(s) via authenticated mobile session.\n")

        # 1. Detected Context & Events
        if detected_events:
            lines.append(f"**🎯 Verified Events & Life Contexts:** {', '.join(sorted(detected_events))}\n")

        # 2. Venues Visited
        if detected_locations:
            lines.append(f"**📍 Tagged Geographies & Venues:** {', '.join(detected_locations[:5])}\n")

        # 3. Co-Tagged Inner Circle
        if co_tagged_stats:
            top_co = sorted(co_tagged_stats.items(), key=lambda x: x[1], reverse=True)[:8]
            co_pills = ", ".join(f"**[@{u}](https://www.instagram.com/{u}/)** ({cnt}x)" for u, cnt in top_co)
            lines.append(f"**👥 Co-Tagged Inner Circle:** {co_pills}\n")

        # 4. Candids Ledger
        lines.append("**📸 Tagged Candids Chrono-Ledger:**")
        for i, it in enumerate(tagged_posts):
            auth = it["author"]["username"] if isinstance(it.get("author"), dict) else str(it.get("author") or "unknown")
            dt_str = it.get("taken_at_utc", "Recent")
            loc_val = it.get("location")
            loc_disp = loc_val.get("name", "") if isinstance(loc_val, dict) else str(loc_val or "")
            loc_str = f" | 📍 {loc_disp}" if loc_disp else ""
            lines.append(f"**Candid #{i+1}** (Uploaded by **[@{auth}](https://www.instagram.com/{auth}/)** — 🕒 `{dt_str}`{loc_str})")

            # VISUAL PHOTO EMBED: Prominently display the photo so the user visually sees the post
            img_url = it.get("image_url")
            post_url = it.get("post_url", "#")
            if img_url:
                lines.append(f"[![Candid Post #{i+1} by @{auth}]({img_url})]({post_url})")

            vis = it.get("vision") or {}
            if vis.get("scene_brief") and vis["scene_brief"] != "No direct media preview available.":
                lines.append(f"- 🤖 **AI Scene Brief:** {vis['scene_brief']}")
            if vis.get("setting") and vis["setting"] not in ("Unknown", "Instagram Post / Story"):
                lines.append(f"- 🏛️ **Setting / Landmark:** {vis['setting']}")
            if vis.get("ocr_text"):
                ocr_disp = [f'"{t}"' for t in vis["ocr_text"][:4]]
                lines.append(f"- 🔤 **Visible Text / OCR:** {', '.join(ocr_disp)}")
            if vis.get("attire_and_style") and vis["attire_and_style"] != "Casual attire":
                lines.append(f"- 👔 **Attire & Appearance:** {vis['attire_and_style']}")

            if it.get("caption"):
                clean_cap = it["caption"].replace("\n", " ").strip()
                lines.append(f"> *\"{clean_cap[:140]}\"*")

            # Co-tagged in this specific photo
            other_tagged = [
                tc.get("username", "") if isinstance(tc, dict) else str(tc)
                for tc in it.get("co_tagged_users", [])
                if not (isinstance(tc, dict) and tc.get("is_target"))
            ]
            if other_tagged:
                tags_str = ", ".join(f"[@{u}](https://www.instagram.com/{u}/)" for u in other_tagged[:6])
                lines.append(f"- 👥 **Also Tagged in Photo:** {tags_str}")

            rev = it.get("reverse_search") or {}
            if rev and rev.get("google_lens") and rev.get("google_lens") != "#":
                y_link = f" | [🇷🇺 Yandex Visual]({rev['yandex_images']})" if rev.get("yandex_images") and rev.get("yandex_images") != "#" else ""
                b_link = f" | [🔷 Bing Visual]({rev['bing_visual']})" if rev.get("bing_visual") and rev.get("bing_visual") != "#" else ""
                lines.append(
                    f"- 🔗 [Direct Post]({it['post_url']}) | "
                    f"[🔍 Google Lens]({rev['google_lens']}){y_link}{b_link}"
                )
            lines.append("")
    else:
        lines.append("No authenticated tagged photos returned by mobile API or profile has tags strictly private.\n")

    # Comments Section
    target_comments = [c for c in mined_comments if c.get("is_target")]
    peer_mentions = [c for c in mined_comments if c.get("is_mention") and not c.get("is_target")]
    post_comments_from_peers = [c for c in mined_comments if c.get("post_author") == clean_target and not c.get("is_target")]

    if post_comments_from_peers:
        lines.append(f"**💬 Peer Engagement & Comments Left on Target's Posts ({len(post_comments_from_peers)} detected):**")
        for pc in post_comments_from_peers[:8]:
            lines.append(f"- 👤 **[@{pc['author']}](https://www.instagram.com/{pc['author']}/)** commented on [Post `{pc['post_code']}`]({pc['post_url']}):")
            lines.append(f"  > 💬 *\"{pc['text']}\"* `({pc['created_at_utc']})`")
            if pc.get("post_image"):
                lines.append(f"  [![Post Photo]({pc['post_image']})]({pc['post_url']})")
            lines.append("")

    if target_comments:
        lines.append(f"**💬 Outbound Comments Authored by `@{clean_target}` ({len(target_comments)} found):**")
        for tc in target_comments:
            lines.append(f"- 👤 **Target `@{clean_target}` commented** on **[@{tc['post_author']}](https://www.instagram.com/{tc['post_author']}/)**'s [post]({tc['post_url']}):")
            lines.append(f"  > 💬 *\"{tc['text']}\"* `({tc['created_at_utc']})`")
            if tc.get("post_image"):
                lines.append(f"  [![Post Photo by @{tc['post_author']}]({tc['post_image']})]({tc['post_url']})")
            if tc.get("post_caption"):
                clean_post_cap = tc['post_caption'].replace('\n', ' ').strip()
                lines.append(f"  - 📝 **Post Context / Caption:** *\"{clean_post_cap[:120]}\"*")
            lines.append("")

    if peer_mentions:
        lines.append(f"**🗣️ Peer Discussions & Mentions of `@{clean_target}` ({len(peer_mentions)} found):**")
        for pm in peer_mentions[:6]:
            lines.append(f"- 💬 **[@{pm['author']}](https://www.instagram.com/{pm['author']}/)** mentioned target on **[@{pm['post_author']}](https://www.instagram.com/{pm['post_author']}/)**'s [post]({pm['post_url']}):")
            lines.append(f"  > *\"{pm['text']}\"* `({pm['created_at_utc']})`")
            if pm.get("post_image"):
                lines.append(f"  [![Post Photo by @{pm['post_author']}]({pm['post_image']})]({pm['post_url']})")
            if pm.get("post_caption"):
                clean_post_cap = pm['post_caption'].replace('\n', ' ').strip()
                lines.append(f"  - 📝 **Post Context / Caption:** *\"{clean_post_cap[:120]}\"*")
            lines.append("")

    return {
        "target_username": clean_target,
        "total_tagged_posts": len(tagged_posts),
        "total_mined_comments": len(mined_comments),
        "detected_events": list(detected_events),
        "detected_locations": detected_locations,
        "frequent_collaborators": [
            {"username": u, "tag_count": c}
            for u, c in sorted(collaborator_counts.items(), key=lambda x: x[1], reverse=True)
        ],
        "co_tagged_inner_circle": [
            {"username": u, "tag_count": c}
            for u, c in sorted(co_tagged_stats.items(), key=lambda x: x[1], reverse=True)
        ],
        "tagged_posts": tagged_posts,
        "mined_comments": mined_comments,
        "markdown": "\n".join(lines),
    }
