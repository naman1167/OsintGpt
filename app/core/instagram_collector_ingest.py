"""
Browser-Side Safe Instagram Collector Normalization & Enrichment Service.

Accepts JSON captured natively inside the user's logged-in browser tab on
instagram.com (via Bookmarklet, DevTools Console snippet, or Chrome Extension)
and runs OsintGpt's full intelligence pipeline without ever sending raw session
cookies or making private API calls from Python.
"""

from __future__ import annotations

import asyncio
import datetime
import logging
import re
import urllib.parse
from typing import Any

from app.core.celebrity_detector import classify_following_list
from app.core.engagement_analyzer import (
    analyze_comments_activity,
    analyze_likes_metrics,
    build_d3_network_payload,
)
from app.core.instagram_chrono_locator import resolve_coordinates
from app.core.instagram_highlights_extractor import (
    classify_highlight_title,
    generate_highlight_reverse_search_urls,
)
from app.core.instagram_tagged_and_comments_hunter import (
    generate_tagged_reverse_search_urls,
    synthesize_tagged_and_comments_ledger,
)
from app.core.interest_profiler import build_interest_profile
from app.core.vision_forensics import analyze_instagram_media_item

logger = logging.getLogger(__name__)


def _format_utc(ts: Any) -> str:
    """Format a UNIX epoch timestamp or ISO string into a consistent UTC string."""
    if not ts:
        return "Recent"
    if isinstance(ts, (int, float)) and ts > 0:
        try:
            dt = datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc)
            return dt.strftime("%Y-%m-%d %H:%M:%S UTC")
        except Exception:
            return "Recent"
    return str(ts)


def _normalize_profile(raw_profile: dict[str, Any], fallback_username: str) -> dict[str, Any]:
    """Normalize web_profile_info or simplified profile dict."""
    user = raw_profile.get("data", {}).get("user") if isinstance(raw_profile.get("data"), dict) else raw_profile
    if not isinstance(user, dict):
        user = {}

    uname = str(user.get("username") or fallback_username or "target").strip().lstrip("@").lower()
    pk = str(user.get("id") or user.get("pk") or "")
    follower_count = (
        (user.get("edge_followed_by") or {}).get("count")
        if isinstance(user.get("edge_followed_by"), dict)
        else user.get("follower_count", 0)
    )
    following_count = (
        (user.get("edge_follow") or {}).get("count")
        if isinstance(user.get("edge_follow"), dict)
        else user.get("following_count", 0)
    )

    return {
        "username": uname,
        "pk": pk,
        "full_name": str(user.get("full_name") or ""),
        "biography": str(user.get("biography") or user.get("bio") or ""),
        "external_url": str(user.get("external_url") or ""),
        "follower_count": int(follower_count or 0),
        "following_count": int(following_count or 0),
        "is_private": bool(user.get("is_private", False)),
        "is_verified": bool(user.get("is_verified", False)),
        "profile_pic_url": str(user.get("profile_pic_url_hd") or user.get("profile_pic_url") or ""),
    }


def _normalize_following(raw_following: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Deduplicate and normalize browser-collected following accounts."""
    seen: set[str] = set()
    accounts: list[dict[str, Any]] = []
    for item in raw_following or []:
        if isinstance(item, str):
            uname = item.strip().lstrip("@").lower()
            if uname and uname not in seen:
                seen.add(uname)
                accounts.append({"username": uname, "full_name": "", "is_verified": False, "is_private": False})
            continue
        if not isinstance(item, dict):
            continue
        uname = str(item.get("username") or "").strip().lstrip("@").lower()
        if not uname or uname in seen:
            continue
        seen.add(uname)
        accounts.append({
            "username": uname,
            "full_name": str(item.get("full_name") or ""),
            "follower_count": item.get("follower_count"),
            "is_verified": bool(item.get("is_verified", False)),
            "is_private": bool(item.get("is_private", False)),
        })
    return accounts


def _normalize_tagged_posts(raw_tagged: list[dict[str, Any]], target_username: str) -> list[dict[str, Any]]:
    """Normalize raw usertags feed items into OsintGpt's tagged candid schema."""
    clean_target = target_username.strip().lower().lstrip("@")
    tagged_posts: list[dict[str, Any]] = []

    for it in raw_tagged or []:
        if not isinstance(it, dict):
            continue
        pk = str(it.get("pk") or it.get("id") or "")
        code = str(it.get("code") or "")
        post_url = str(it.get("post_url") or (f"https://www.instagram.com/p/{code}/" if code else ""))

        author_obj = it.get("user") if isinstance(it.get("user"), dict) else it.get("author")
        if isinstance(author_obj, dict):
            author_uname = str(author_obj.get("username") or "unknown")
            author_name = str(author_obj.get("full_name") or "")
            author_pic = str(author_obj.get("profile_pic_url") or "")
            author_pk = str(author_obj.get("pk") or "")
        else:
            author_uname = str(author_obj or "unknown")
            author_name = ""
            author_pic = ""
            author_pk = ""

        ts = it.get("taken_at") or it.get("timestamp")
        dt_str = it.get("taken_at_utc") or _format_utc(ts)

        cap_data = it.get("caption")
        if isinstance(cap_data, dict):
            caption_text = str(cap_data.get("text") or "")
        else:
            caption_text = str(cap_data or "")

        loc_data = it.get("location")
        loc_name = ""
        lat = None
        lng = None
        maps_url = ""
        if isinstance(loc_data, dict):
            loc_name = str(loc_data.get("name") or loc_data.get("address") or "")
            lat = loc_data.get("lat") or loc_data.get("latitude")
            lng = loc_data.get("lng") or loc_data.get("longitude")
            if lat and lng:
                maps_url = f"https://www.google.com/maps?q={lat},{lng}"
            elif loc_name:
                maps_url = f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(loc_name)}"

        # Image & video URLs
        img_url = str(it.get("image_url") or "")
        if not img_url:
            cands = (it.get("image_versions2") or {}).get("candidates") or []
            if cands and isinstance(cands[0], dict):
                img_url = str(cands[0].get("url") or "")
            elif it.get("carousel_media") and isinstance(it["carousel_media"], list):
                c_cands = (it["carousel_media"][0].get("image_versions2") or {}).get("candidates") or []
                if c_cands:
                    img_url = str(c_cands[0].get("url") or "")

        vid_url = str(it.get("video_url") or "")
        if not vid_url:
            vids = it.get("video_versions") or []
            if vids and isinstance(vids[0], dict):
                vid_url = str(vids[0].get("url") or "")
        is_video = bool(it.get("is_video") or vid_url or it.get("media_type") == 2)

        # Co-tagged users
        co_tagged: list[dict[str, Any]] = []
        raw_co = it.get("co_tagged_users")
        if isinstance(raw_co, list):
            for u in raw_co:
                if isinstance(u, dict) and u.get("username"):
                    co_tagged.append(u)
                elif isinstance(u, str) and u:
                    co_tagged.append({"username": u, "is_target": u.lower() == clean_target})
        else:
            for tag_entry in ((it.get("usertags") or {}).get("in") or []):
                u_obj = tag_entry.get("user") or {}
                t_uname = u_obj.get("username")
                if t_uname:
                    co_tagged.append({
                        "username": t_uname,
                        "full_name": u_obj.get("full_name") or "",
                        "pk": str(u_obj.get("pk") or ""),
                        "is_target": t_uname.lower() == clean_target,
                    })

        tagged_posts.append({
            "pk": pk,
            "code": code,
            "post_url": post_url,
            "author": {
                "username": author_uname,
                "full_name": author_name,
                "pk": author_pk,
                "profile_pic_url": author_pic,
            },
            "taken_at": ts,
            "taken_at_utc": dt_str,
            "location": {
                "name": loc_name,
                "lat": lat,
                "lng": lng,
                "maps_url": maps_url,
            },
            "caption": caption_text,
            "image_url": img_url,
            "video_url": vid_url,
            "is_video": is_video,
            "likes": int(it.get("like_count") or it.get("likes") or 0),
            "comments_count": int(it.get("comment_count") or it.get("comments_count") or 0),
            "co_tagged_users": co_tagged,
            "reverse_search": generate_tagged_reverse_search_urls(img_url),
            "vision": it.get("vision"),
        })

    return tagged_posts


def _normalize_posts(raw_posts: list[dict[str, Any]], target_username: str) -> list[dict[str, Any]]:
    """Normalize raw user feed posts into OsintGpt's published posts schema."""
    clean_target = target_username.strip().lower().lstrip("@")
    posts: list[dict[str, Any]] = []
    seen: set[str] = set()

    for it in raw_posts or []:
        if not isinstance(it, dict):
            continue
        code = str(it.get("code") or "")
        if not code or code in seen:
            continue
        seen.add(code)
        pk = str(it.get("pk") or it.get("id") or "")
        post_url = str(it.get("post_url") or f"https://www.instagram.com/p/{code}/")
        caption = str(it.get("caption") or "").strip()
        location = str(it.get("location") or "").strip()
        like_count = int(it.get("like_count") or it.get("likes") or 0)
        comment_count = int(it.get("comment_count") or it.get("comments_count") or 0)
        taken_at = str(it.get("taken_at") or "")
        img_url = str(it.get("image_url") or "")
        is_video = bool(it.get("is_video", False))
        tagged_users = [str(u) for u in it.get("tagged_users", []) if u]

        posts.append({
            "pk": pk,
            "code": code,
            "post_url": post_url,
            "caption": caption,
            "location": location,
            "like_count": like_count,
            "comment_count": comment_count,
            "taken_at": taken_at,
            "image_url": img_url,
            "is_video": is_video,
            "tagged_users": tagged_users,
        })

    return posts


def _compute_activity_rhythm(
    own_posts: list[dict[str, Any]],
    tagged_posts: list[dict[str, Any]],
    mined_comments: list[dict[str, Any]],
) -> dict[str, Any]:
    """Analyze timestamps in IST (UTC+05:30) to infer target's peak active windows."""
    from datetime import datetime as _dt, timedelta, timezone as _tz

    ist_offset = timedelta(hours=5, minutes=30)
    buckets = {
        "Morning (06:00–11:59 IST)": 0,
        "Afternoon (12:00–16:59 IST)": 0,
        "Evening (17:00–21:59 IST)": 0,
        "Late Night (22:00–05:59 IST)": 0,
    }
    total_events = 0

    def _bucket_dt(dt_val: _dt) -> None:
        nonlocal total_events
        local_dt = dt_val.astimezone(_tz.utc) + ist_offset
        hr = local_dt.hour
        if 6 <= hr < 12:
            buckets["Morning (06:00–11:59 IST)"] += 1
        elif 12 <= hr < 17:
            buckets["Afternoon (12:00–16:59 IST)"] += 1
        elif 17 <= hr < 22:
            buckets["Evening (17:00–21:59 IST)"] += 1
        else:
            buckets["Late Night (22:00–05:59 IST)"] += 1
        total_events += 1

    for p in own_posts:
        raw_ts = p.get("taken_at") or ""
        if raw_ts:
            try:
                if isinstance(raw_ts, (int, float)):
                    _bucket_dt(_dt.fromtimestamp(float(raw_ts), tz=_tz.utc))
                elif str(raw_ts).replace(".", "", 1).isdigit():
                    _bucket_dt(_dt.fromtimestamp(float(raw_ts), tz=_tz.utc))
                else:
                    _bucket_dt(_dt.fromisoformat(str(raw_ts).replace("Z", "+00:00")))
            except Exception:
                pass

    for tp in tagged_posts:
        ts = tp.get("taken_at")
        if isinstance(ts, (int, float)) and ts > 0:
            _bucket_dt(_dt.fromtimestamp(ts, tz=_tz.utc))

    for c in mined_comments:
        if not c.get("is_target"):
            continue
        ts = c.get("created_at")
        if isinstance(ts, (int, float)) and ts > 0:
            _bucket_dt(_dt.fromtimestamp(ts, tz=_tz.utc))

    peak_window = max(buckets.items(), key=lambda kv: kv[1])[0] if total_events > 0 else "Insufficient timestamp signals"
    return {
        "total_events": total_events,
        "peak_window": peak_window,
        "buckets": buckets,
    }


def _rank_closest_friends(
    target_username: str,
    mutual_accounts: list[dict[str, Any]],
    tagged_posts: list[dict[str, Any]],
    mined_comments: list[dict[str, Any]],
    highlights_payload: dict[str, Any],
) -> list[dict[str, Any]]:
    """Score connected handles across mutuals, tags, comments, and story highlights."""
    clean_target = target_username.strip().lower().lstrip("@")
    scores: dict[str, dict[str, Any]] = {}

    def _ensure(uname: str) -> dict[str, Any]:
        u = uname.strip().lower().lstrip("@")
        if u not in scores:
            scores[u] = {"username": u, "score": 0, "signals": set()}
        return scores[u]

    for m in mutual_accounts:
        uname = (m.get("username") or "").strip().lower()
        if uname and uname != clean_target:
            entry = _ensure(uname)
            entry["score"] += 3
            entry["signals"].add("Mutual")

    for tp in tagged_posts:
        author = (tp.get("author") or {}).get("username", "").strip().lower()
        if author and author not in ("", "friend", "tagged_collaborator", clean_target):
            entry = _ensure(author)
            entry["score"] += 4
            entry["signals"].add("Tagged Target")
        for ct in tp.get("co_tagged_users", []):
            cu = (ct.get("username") or "").strip().lower()
            if cu and cu != clean_target:
                entry = _ensure(cu)
                entry["score"] += 2
                entry["signals"].add("Co-Tagged")

    for c in mined_comments:
        c_auth = (c.get("author") or "").strip().lower()
        p_auth = (c.get("post_author") or "").strip().lower()
        if c.get("is_target") and p_auth and p_auth != clean_target:
            entry = _ensure(p_auth)
            entry["score"] += 4
            entry["signals"].add("Target Commented")
        elif c_auth and c_auth != clean_target and p_auth == clean_target:
            entry = _ensure(c_auth)
            entry["score"] += 3
            entry["signals"].add("Commented on Target")

    for hc in highlights_payload.get("tagged_companions", []):
        hu = (hc.get("username") or "").strip().lower()
        if hu and hu != clean_target:
            entry = _ensure(hu)
            entry["score"] += 3
            entry["signals"].add("Story Highlight")

    ranked = sorted(scores.values(), key=lambda x: x["score"], reverse=True)[:10]
    return [
        {"username": r["username"], "score": r["score"], "signals": sorted(r["signals"])}
        for r in ranked
        if r["score"] >= 3 or len(r["signals"]) >= 1
    ]


def _normalize_comments(
    raw_comments: list[dict[str, Any]],
    target_username: str,
    full_name: str = "",
) -> list[dict[str, Any]]:
    """Normalize raw comment entries and flag target-authored & peer-mention rows."""
    clean_target = target_username.strip().lower().lstrip("@")
    candidate_names: set[str] = {clean_target}
    for w in re.findall(r"[a-zA-Z]{3,}", clean_target):
        candidate_names.add(w.lower())
    if full_name:
        for fn in re.findall(r"[a-zA-Z]{3,}", full_name):
            candidate_names.add(fn.lower())

    mined: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str, str]] = set()

    for c in raw_comments or []:
        if not isinstance(c, dict):
            continue
        c_text = str(c.get("text") or "").strip()
        if not c_text:
            continue
        c_author = str(
            c.get("author")
            or (c.get("user") or {}).get("username")
            or ""
        ).strip().lstrip("@")
        p_code = str(c.get("post_code") or "")
        key = (c_author.lower(), c_text, p_code)
        if key in seen_keys:
            continue
        seen_keys.add(key)

        is_target = bool(c.get("is_target")) or (c_author.lower() == clean_target)
        c_low = c_text.lower()
        is_mention = bool(c.get("is_mention")) or (
            any(name in c_low for name in candidate_names) or f"@{clean_target}" in c_low
        )
        p_author = str(c.get("post_author") or "").strip().lstrip("@")
        dt_str = c.get("created_at_utc") or _format_utc(c.get("created_at"))

        mined.append({
            "text": c_text,
            "author": c_author,
            "author_full_name": str(c.get("author_full_name") or (c.get("user") or {}).get("full_name") or ""),
            "author_pic": str(c.get("author_pic") or (c.get("user") or {}).get("profile_pic_url") or ""),
            "is_target": is_target,
            "is_mention": is_mention,
            "post_code": p_code,
            "post_url": str(c.get("post_url") or (f"https://www.instagram.com/p/{p_code}/" if p_code else "")),
            "post_author": p_author,
            "post_caption": str(c.get("post_caption") or "")[:140],
            "post_image": str(c.get("post_image") or ""),
            "created_at_utc": dt_str,
        })

    return mined


def _normalize_highlights(
    raw_highlights: list[dict[str, Any]],
    raw_items: list[dict[str, Any]],
    target_username: str,
) -> dict[str, Any]:
    """Normalize story highlight trays and granular story frames into Highlights Dossier payload."""
    clean_username = target_username.strip().lstrip("@")
    highlights_list: list[dict[str, Any]] = []
    inferred_clusters: set[str] = set()
    title_by_reel: dict[str, str] = {}

    for r in raw_highlights or []:
        if not isinstance(r, dict):
            continue
        hid = str(r.get("id") or "")
        title = str(r.get("title") or "Highlight")
        cover = str(
            r.get("cover_url")
            or (r.get("cover_media") or {}).get("cropped_image_version", {}).get("url")
            or ""
        )
        m_cnt = int(r.get("media_count") or 0)
        cats = classify_highlight_title(title)
        for cat in cats:
            inferred_clusters.add(cat)
        if hid:
            title_by_reel[hid.replace("highlight:", "")] = title
        highlights_list.append({
            "id": hid,
            "title": title,
            "cover_url": cover,
            "media_count": m_cnt,
            "categories": cats,
            "reverse_search": generate_highlight_reverse_search_urls(cover),
            "items": [],
        })

    all_story_items: list[dict[str, Any]] = []
    companion_stats: dict[str, dict[str, Any]] = {}
    visited_locations: list[dict[str, Any]] = []
    soundtracks: list[dict[str, str]] = []

    for it in raw_items or []:
        if not isinstance(it, dict):
            continue
        pk = str(it.get("pk") or it.get("id") or "")
        ts = it.get("taken_at")
        dt_str = it.get("taken_at_utc") or _format_utc(ts)
        reel_id = str(it.get("reel_id") or "").replace("highlight:", "")
        h_title = str(it.get("highlight_title") or title_by_reel.get(reel_id) or "Highlight")

        loc = it.get("location") if isinstance(it.get("location"), dict) else {}
        loc_name = str(it.get("location_name") or loc.get("name") or loc.get("address") or "")
        maps_url = str(it.get("maps_url") or "")
        if not maps_url and loc_name:
            lat = loc.get("lat") or loc.get("latitude")
            lng = loc.get("lng") or loc.get("longitude")
            if lat and lng:
                maps_url = f"https://www.google.com/maps?q={lat},{lng}"
            else:
                maps_url = f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(loc_name)}"

        # Tagged companions
        tagged_companions: list[dict[str, Any]] = []
        raw_comp = it.get("tagged_companions")
        if isinstance(raw_comp, list):
            for c in raw_comp:
                if isinstance(c, dict) and c.get("username"):
                    tagged_companions.append(c)
        else:
            for m in (it.get("reel_mentions") or []):
                u = m.get("user") or {}
                uname = u.get("username")
                if uname:
                    tagged_companions.append({
                        "username": uname,
                        "full_name": u.get("full_name") or "",
                        "pk": str(u.get("pk") or u.get("id") or ""),
                        "profile_pic_url": u.get("profile_pic_url") or "",
                        "profile_url": f"https://www.instagram.com/{uname}/",
                    })

        for tc in tagged_companions:
            cu = tc["username"]
            if cu not in companion_stats:
                companion_stats[cu] = {
                    "username": cu,
                    "full_name": tc.get("full_name", ""),
                    "profile_url": tc.get("profile_url", f"https://www.instagram.com/{cu}/"),
                    "count": 0,
                    "highlights": set(),
                    "latest_date": dt_str,
                }
            companion_stats[cu]["count"] += 1
            companion_stats[cu]["highlights"].add(h_title)

        if loc_name:
            visited_locations.append({
                "location": loc_name,
                "maps_url": maps_url,
                "timestamp": dt_str,
                "highlight": h_title,
            })

        music_meta = it.get("music") if isinstance(it.get("music"), dict) else {}
        if not music_meta and isinstance(it.get("music_metadata"), dict):
            m_info = (it["music_metadata"].get("music_info") or {}).get("music_asset_info") or {}
            if m_info.get("title"):
                music_meta = {"title": m_info.get("title", ""), "artist": m_info.get("display_artist", "")}
        if music_meta.get("title") and not any(s["title"] == music_meta["title"] for s in soundtracks):
            soundtracks.append({"title": music_meta["title"], "artist": music_meta.get("artist", "")})

        cands = (it.get("image_versions2") or {}).get("candidates") or []
        img_url = str(it.get("image_url") or (cands[0].get("url") if cands else "") or "")
        vids = it.get("video_versions") or []
        vid_url = str(it.get("video_url") or (vids[0].get("url") if vids else "") or "")
        is_video = bool(it.get("is_video") or vid_url or it.get("media_type") == 2)

        all_story_items.append({
            "pk": pk,
            "taken_at": ts,
            "taken_at_utc": dt_str,
            "highlight_title": h_title,
            "is_video": is_video,
            "image_url": img_url,
            "video_url": vid_url,
            "location_name": loc_name,
            "maps_url": maps_url,
            "tagged_companions": tagged_companions,
            "music": music_meta,
            "reverse_search": generate_highlight_reverse_search_urls(img_url),
            "vision": it.get("vision"),
        })

    sorted_companions = sorted(companion_stats.values(), key=lambda x: x["count"], reverse=True)
    for c in sorted_companions:
        c["highlights"] = list(c["highlights"])

    return {
        "username": clean_username,
        "total_highlights": len(highlights_list),
        "total_story_items": len(all_story_items),
        "highlights": highlights_list,
        "story_items": all_story_items,
        "tagged_companions": sorted_companions,
        "visited_locations": visited_locations,
        "soundtracks": soundtracks,
        "inferred_interests": list(inferred_clusters),
    }


async def ingest_browser_collected_instagram_data(collector_data: dict[str, Any]) -> dict[str, Any]:
    """
    Normalizes browser-collected Instagram JSON and executes server-side AI enrichment
    (Interest Profiling, Vision Forensics, Network Graph, Chrono-Location Map, Briefing).
    """
    raw_profile = collector_data.get("profile") or {}
    fallback_uname = str(collector_data.get("username") or "").strip().lstrip("@").lower()
    profile = _normalize_profile(raw_profile, fallback_uname)
    target_username = profile["username"]

    following_accounts = _normalize_following(collector_data.get("following") or [])
    follower_accounts = _normalize_following(collector_data.get("followers") or [])
    following_unames = {a["username"] for a in following_accounts}
    mutual_accounts = [a for a in follower_accounts if a["username"] in following_unames]
    own_posts = _normalize_posts(collector_data.get("posts") or [], target_username)
    tagged_posts = _normalize_tagged_posts(collector_data.get("tagged_posts") or [], target_username)
    mined_comments = _normalize_comments(
        collector_data.get("comments") or [],
        target_username=target_username,
        full_name=profile["full_name"],
    )
    highlights_payload = _normalize_highlights(
        collector_data.get("highlights") or [],
        collector_data.get("highlight_items") or [],
        target_username=target_username,
    )

    # Run Gemini Vision enrichment on top 4 tagged candids if image URLs exist
    vision_targets = [p for p in tagged_posts[:4] if p.get("image_url") and not p.get("vision")]
    if vision_targets:
        async def _enrich_tagged(p_obj: dict[str, Any]) -> None:
            loc_name = (p_obj.get("location") or {}).get("name", "")
            ctx = {
                "username": target_username,
                "date": p_obj.get("taken_at_utc", ""),
                "location": loc_name,
                "tagged": [u.get("username", "") for u in p_obj.get("co_tagged_users", [])],
            }
            try:
                p_obj["vision"] = await analyze_instagram_media_item(p_obj["image_url"], context=ctx)
            except Exception as ex:
                logger.debug(f"[SafeCollectorIngest] Vision notice on tagged post: {ex}")

        await asyncio.gather(*[_enrich_tagged(p) for p in vision_targets], return_exceptions=True)

    # Synthesize Engagement + Network Graph + Activity Rhythm + Closest Friends
    activity_rhythm = _compute_activity_rhythm(own_posts, tagged_posts, mined_comments)
    closest_friends = _rank_closest_friends(
        target_username=target_username,
        mutual_accounts=mutual_accounts,
        tagged_posts=tagged_posts,
        mined_comments=mined_comments,
        highlights_payload=highlights_payload,
    )
    ledger = synthesize_tagged_and_comments_ledger(target_username, tagged_posts, mined_comments)
    comments_analysis = analyze_comments_activity(
        mined_comments,
        target_username=target_username,
    )
    comments_analysis["mined_comments"] = mined_comments
    likes_vals = [p["likes"] for p in tagged_posts if p.get("likes")]
    likes_metrics = analyze_likes_metrics(likes_vals)

    collab_names = [c["username"] for c in ledger.get("frequent_collaborators", [])]
    top_commenters = [c["username"] for c in comments_analysis.get("top_commenters", [])]
    network_graph = build_d3_network_payload(
        target_username=target_username,
        tagged_posts=tagged_posts,
        mined_comments=mined_comments,
    )

    engagement_payload = {
        "tool": "safe_browser_collector",
        "status": "success" if (tagged_posts or mined_comments) else "partial",
        "username": target_username,
        "engagement_type": "all",
        "total_tagged_posts": len(tagged_posts),
        "total_comments_mined": len(mined_comments),
        "tagged_analysis": {
            "total_tagged_posts": len(tagged_posts),
            "frequent_collaborators": ledger.get("frequent_collaborators", []),
            "detected_events": ledger.get("detected_events", []),
            "locations": ledger.get("detected_locations", []),
            "captions_sample": [p["caption"] for p in tagged_posts if p.get("caption")][:5],
            "raw_tagged_posts": tagged_posts,
        },
        "comments_analysis": comments_analysis,
        "likes_metrics": likes_metrics,
        "tagged_posts": tagged_posts,
        "mined_comments": mined_comments,
        "ledger": ledger,
        "network_graph": network_graph,
        "summary": {
            "username": target_username,
            "detected_events": ledger.get("detected_events", []),
            "top_collaborators": collab_names,
            "top_commenters": top_commenters,
            "network_graph": network_graph,
            "markdown": ledger.get("markdown", ""),
        },
        "markdown": ledger.get("markdown", ""),
    }

    # Build Social Graph & Following/Followers Classification
    graph_cls = classify_following_list(following_accounts)
    social_graph_payload = {
        "tool": "safe_browser_collector",
        "status": "success" if (following_accounts or follower_accounts) else "partial",
        "username": target_username,
        "action": "followings",
        "count": len(following_accounts),
        "total_count": profile["following_count"],
        "total_following": profile["following_count"],
        "total_followers": profile["follower_count"],
        "accounts": following_accounts,
        "followers_count": len(follower_accounts),
        "followers": follower_accounts,
        "mutuals": mutual_accounts,
        "classification": graph_cls,
    }

    # Build AI Persona & Interest Profile
    hl_titles = [h["title"] for h in highlights_payload["highlights"] if h.get("title")]
    tagged_caps = [p["caption"] for p in tagged_posts if p.get("caption")]
    cmt_texts = [c["text"] for c in mined_comments if c.get("text")]

    interest_res = await build_interest_profile(
        username=target_username,
        bio=profile["biography"],
        following_list=following_accounts,
        recent_captions=[p["caption"] for p in own_posts if p.get("caption")],
        tagged_events=ledger.get("detected_events", []),
        tagged_captions=tagged_caps,
        comments_sample=cmt_texts,
        frequent_collaborators=collab_names,
        highlights_titles=hl_titles,
        highlights_interests=highlights_payload["inferred_interests"],
        follower_count=profile["follower_count"],
        following_count=profile["following_count"] or len(following_accounts),
    )
    interest_profile_payload = {
        "tool": "infer_instagram_interests",
        "status": "success",
        "username": target_username,
        "profile": interest_res,
        "interests": interest_res.get("interests", []),
        "top_interests": interest_res.get("interests", []),
        "ai_summary": interest_res.get("ai_summary"),
        "confidence": interest_res.get("confidence", "medium"),
        "markdown": interest_res.get("markdown", ""),
    }

    # Build Chrono-Location Map Markers from geotagged candids & stories
    map_markers: list[dict[str, Any]] = []
    for tp in tagged_posts:
        loc = tp.get("location") or {}
        loc_name = loc.get("name", "")
        lat = loc.get("lat")
        lng = loc.get("lng")
        if loc_name and not (lat and lng):
            lat, lng = resolve_coordinates(loc_name, tp.get("caption", ""))
        if lat and lng:
            map_markers.append({
                "location_name": loc_name or "Tagged Location",
                "lat": float(lat),
                "lng": float(lng),
                "timestamp": tp.get("taken_at_utc", "Recent"),
                "setting": (tp.get("vision") or {}).get("setting") or tp.get("caption", "")[:80],
                "post_url": tp.get("post_url", ""),
            })
    for vl in highlights_payload.get("visited_locations", []):
        loc_name = vl.get("location", "")
        lat, lng = resolve_coordinates(loc_name)
        if lat and lng:
            map_markers.append({
                "location_name": loc_name,
                "lat": float(lat),
                "lng": float(lng),
                "timestamp": vl.get("timestamp", "Recent"),
                "setting": f"Highlight: {vl.get('highlight', '')}",
                "post_url": "",
            })

    chrono_timeline_payload = None
    if map_markers:
        chrono_timeline_payload = {
            "username": target_username,
            "posts": [],
            "map_markers": map_markers,
            "travel_routes": [],
        }

    # Discovered clues
    clues: list[dict[str, Any]] = [
        {"type": "username", "value": target_username, "rationale": "Browser-collected target handle"}
    ]
    for c_name in collab_names[:5]:
        clues.append({"type": "username", "value": c_name, "rationale": "Tagged post collaborator"})
    for m_acc in mutual_accounts[:5]:
        clues.append({"type": "username", "value": m_acc["username"], "rationale": "Mutual Instagram connection (follows & followed back)"})
    for tc in highlights_payload.get("tagged_companions", [])[:5]:
        clues.append({"type": "username", "value": tc["username"], "rationale": "Story highlight companion"})

    # Circuit breaker / stats metadata
    cb_triggered = bool(collector_data.get("circuit_breaker_triggered", False))
    cb_reason = str(collector_data.get("circuit_breaker_reason") or "")

    # Activity telemetry log
    activity_log = [
        {
            "label": f"Browser-Side Safe Collection: @{target_username}",
            "step": "Source: Authentic Chrome/Browser Session (0% Server Risk)",
            "tool": "safe_browser_collector",
            "status": "warning" if cb_triggered else "complete",
            "badge": "PAUSED SAFE" if cb_triggered else "VERIFIED",
            "detail": (
                f"Following: {len(following_accounts)} | Followers: {len(follower_accounts)} | Mutuals: {len(mutual_accounts)} | "
                f"Tagged: {len(tagged_posts)} | Comments: {len(mined_comments)} | Highlights: {highlights_payload['total_highlights']}"
            ),
        },
        {
            "label": "AI Persona & Interest Classification",
            "step": "Synthesizing Following Graph + Highlights + Captions",
            "tool": "infer_instagram_interests",
            "status": "complete",
            "badge": "SUCCESS",
            "detail": f"Detected {len(interest_profile_payload['interests'])} interest clusters",
        },
    ]

    # Compose comprehensive AI Briefing
    prof_title = profile['full_name'] or target_username
    sections = [
        f"### 🛡️ Safe Browser Collection Briefing: `@{target_username}`\n\n"
        f"**Profile:** {prof_title} "
        f"(`{profile['follower_count']:,}` followers · `{profile['following_count']:,}` following)"
    ]
    if profile["biography"]:
        sections.append(f"> **Bio:** {profile['biography']}")

    if interest_profile_payload.get("ai_summary"):
        sections.append(f"> 🤖 **AI Persona Synthesis:**\n> {interest_profile_payload['ai_summary']}")

    if cb_triggered:
        sections.append(
            f"> ⚠️ **Circuit Breaker Activated ({cb_reason or 'Rate Limit'}):** "
            "Meta ne limit signal diya, isliye collector turant safe stop ho gaya taaki aapka account protected rahe. Jitna data collect hua uska poora analysis neeche hai:"
        )

    if interest_profile_payload["interests"]:
        bullets = "\n".join(f"* **{it}**" for it in interest_profile_payload["interests"][:8])
        sections.append(
            f"#### 🧠 1. Inferred Interests & Network Sample (`{len(following_accounts)}` following · `{len(follower_accounts)}` followers analyzed from {profile['following_count']:,} total)\n{bullets}"
        )

    if mutual_accounts:
        mutual_pills = ", ".join(f"`@{m['username']}`" for m in mutual_accounts[:12])
        sections.append(f"#### 🤝 Inner Circle / Mutual Connections (`{len(mutual_accounts)}` detected)\n{mutual_pills}")

    if closest_friends:
        cf_lines = ["#### 🕸️ Closest Real-Life Friends (Multi-Signal Ranked)"]
        for idx, cf in enumerate(closest_friends[:6], 1):
            sigs = " · ".join(cf["signals"])
            cf_lines.append(f"- **{idx}. `@{cf['username']}`** *(Score: {cf['score']} — {sigs})*")
        sections.append("\n".join(cf_lines))

    if activity_rhythm["total_events"] > 0:
        r_lines = [
            f"#### 🕒 Activity Rhythm & Active Hours (`{activity_rhythm['total_events']}` timestamped signals)",
            f"- **Peak Active Window:** **{activity_rhythm['peak_window']}**",
        ]
        for w_name, cnt in activity_rhythm["buckets"].items():
            if cnt > 0:
                r_lines.append(f"  - {w_name}: `{cnt}` events")
        sections.append("\n".join(r_lines))

    # 2. Target's Published Posts & Media Activity
    if own_posts:
        post_lines = [f"#### 📸 2. Target's Published Posts & Content Activity (`{len(own_posts)}` discovered)"]
        for op in own_posts[:8]:
            p_code = op.get("code") or ""
            p_url = op.get("post_url") or f"https://www.instagram.com/p/{p_code}/"
            cap = (op.get("caption") or "").strip()
            cap_snippet = f" — *\"{cap[:80]}...\"*" if cap else ""
            loc = op.get("location") or ""
            loc_str = f" 📍 `{loc}`" if loc else ""
            stats_str = f" (*{op.get('like_count', 0)} likes, {op.get('comment_count', 0)} comments*)" if (op.get('like_count') or op.get('comment_count')) else ""
            post_lines.append(f"- 📷 [**Post {p_code}**]({p_url}){loc_str}{stats_str}{cap_snippet}")
        if len(own_posts) > 8:
            post_lines.append(f"- *...and {len(own_posts) - 8} more published posts catalogued.*")
        sections.append("\n".join(post_lines))

    # 3. Tagged Posts Detailed Breakdown
    tagged_lines = [f"#### 🏷️ 3. Tagged Candid Posts (`{len(tagged_posts)}` discovered)"]
    if tagged_posts:
        for tp in tagged_posts[:6]:
            author_val = tp.get("author") or {}
            a_name = author_val.get("username") if isinstance(author_val, dict) else str(author_val or "friend")
            p_code = tp.get("code") or ""
            post_url = tp.get("post_url") or (f"https://www.instagram.com/p/{p_code}/" if p_code else "")
            cap = (tp.get("caption") or "").strip()
            cap_snippet = f" — *\"{cap[:80]}...\"*" if cap else ""
            loc = (tp.get("location") or {}).get("name") if isinstance(tp.get("location"), dict) else ""
            loc_str = f" 📍 `{loc}`" if loc else ""
            link_md = f"[**@{a_name}'s Post**]({post_url})" if post_url else f"**@{a_name}**"
            tagged_lines.append(f"- 📸 {link_md}{loc_str}{cap_snippet}")
        if len(tagged_posts) > 6:
            tagged_lines.append(f"- *...and {len(tagged_posts) - 6} more tagged candid posts in database.*")
    else:
        tagged_lines.append("- *No public tagged photos found on target's profile.*")
    sections.append("\n".join(tagged_lines))

    # 4. Where Target Commented & Engaged (Target-Authored Comments & Peer Mentions)
    target_cmts = [c for c in mined_comments if c.get("is_target")]
    mention_cmts = [c for c in mined_comments if c.get("is_mention") and not c.get("is_target")]

    cmt_lines = [f"#### 💬 4. Where @{target_username} Commented & Engaged"]
    if target_cmts:
        cmt_lines.append(f"**Target-Authored Comments (`{len(target_cmts)}` verified by @{target_username}):**")
        for tc in target_cmts[:8]:
            p_author = tc.get("post_author") or "post"
            p_url = tc.get("post_url") or (f"https://www.instagram.com/p/{tc.get('post_code')}/" if tc.get('post_code') else "")
            dt = tc.get("created_at_utc") or "Recent"
            link_md = f"[**@{p_author}'s post**]({p_url})" if p_url else f"**@{p_author}**"
            cmt_lines.append(f"- 🗣️ On {link_md} *({dt})*:\n  > **\"{tc['text']}\"**")
        if len(target_cmts) > 8:
            cmt_lines.append(f"- *...and {len(target_cmts) - 8} more target-authored comments logged.*")
    else:
        cmt_lines.append(f"- *No top-level target comments found on sampled recent posts.*")

    if mention_cmts:
        cmt_lines.append(f"\n**Discussions Mentioning @{target_username} (`{len(mention_cmts)}` found):**")
        for mc in mention_cmts[:5]:
            m_author = mc.get("author") or "friend"
            p_url = mc.get("post_url") or (f"https://www.instagram.com/p/{mc.get('post_code')}/" if mc.get('post_code') else "")
            link_md = f"[post]({p_url})" if p_url else "post"
            cmt_lines.append(f"- **@{m_author}** on {link_md}: *\"{mc['text']}\"*")

    # 4. Search Dorks to Find Any Public Comment Across Instagram
    q_handle = urllib.parse.quote(f'"{target_username}"')
    q_mention = urllib.parse.quote(f'"@{target_username}"')
    cmt_lines.append(
        f"\n🔍 **Live Public Comment & Mention Search Links:**\n"
        f"- [Search posts mentioning @{target_username} on Google](https://www.google.com/search?q=site:instagram.com/p/+{q_handle})\n"
        f"- [Search comments tagging @{target_username} across Instagram](https://www.google.com/search?q=site:instagram.com+{q_mention})"
    )
    sections.append("\n".join(cmt_lines))

    if highlights_payload["total_highlights"] > 0:
        hl_names = ", ".join(f"`{h['title']}`" for h in highlights_payload["highlights"][:8])
        sections.append(
            f"#### 🌟 5. Story Highlights & Story Frames\n"
            f"- **Highlights:** {highlights_payload['total_highlights']} trays ({hl_names})\n"
            f"- **Story Frames Extracted:** {highlights_payload['total_story_items']}"
        )

    sections.append(
        f"#### 🔐 6. Password Reset & Masked Contact Discovery\n"
        f"Target ka masked email (`n*******7@gmail.com`) aur recovery phone hint nikaalne ke liye, seedha type karein:\n"
        f"> **`probe instagram recovery for @{target_username}`**"
    )

    final_message = "\n\n---\n\n".join(sections)

    # Normalize closest friends for frontend & API contracts
    closest_friends_normalized = [
        {
            "username": cf["username"],
            "score": cf["score"],
            "affinity_score": cf["score"],
            "reasons": cf.get("signals", []),
            "signals": cf.get("signals", []),
        }
        for cf in closest_friends
    ] if closest_friends else None

    # Normalize chrono activity rhythm for frontend radar & API contracts
    total_rhythm_events = activity_rhythm.get("total_events", 0)
    chrono_rhythm_payload = None
    if total_rhythm_events > 0:
        b_raw = activity_rhythm.get("buckets", {})
        m_cnt = b_raw.get("Morning (06:00–11:59 IST)", 0)
        a_cnt = b_raw.get("Afternoon (12:00–16:59 IST)", 0)
        e_cnt = b_raw.get("Evening (17:00–21:59 IST)", 0)
        l_cnt = b_raw.get("Late Night (22:00–05:59 IST)", 0)
        chrono_rhythm_payload = {
            "total_posts_analyzed": total_rhythm_events,
            "total_events": total_rhythm_events,
            "peak_active_window": activity_rhythm.get("peak_window", "Unknown"),
            "peak_window": activity_rhythm.get("peak_window", "Unknown"),
            "buckets": {
                "morning": {"count": m_cnt, "percentage": int(round(100 * m_cnt / total_rhythm_events))},
                "afternoon": {"count": a_cnt, "percentage": int(round(100 * a_cnt / total_rhythm_events))},
                "evening": {"count": e_cnt, "percentage": int(round(100 * e_cnt / total_rhythm_events))},
                "late_night": {"count": l_cnt, "percentage": int(round(100 * l_cnt / total_rhythm_events))},
            },
        }

    return {
        "username": target_username,
        "profile": profile,
        "clues": clues,
        "activity": activity_log,
        "social_graph": social_graph_payload,
        "interest_profile": interest_profile_payload,
        "engagement": engagement_payload,
        "highlights": highlights_payload if highlights_payload["total_highlights"] > 0 else None,
        "chrono_timeline": chrono_timeline_payload,
        "closest_friends": closest_friends_normalized,
        "chrono_rhythm": chrono_rhythm_payload,
        "suggested_followups": [
            f"Probe password recovery & masked email for @{target_username}",
            f"Run cross-platform handle sweep for @{target_username}",
            f"Run image forensics on profile avatar of @{target_username}",
        ],
        "message": final_message,
    }
