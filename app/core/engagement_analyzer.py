"""
Engagement Intelligence Analyzer for Instagram OSINT.

Analyzes interactive engagement data for an Instagram target:
1. Tagged Photos / Posts: Who tagged the target, captions, event context, and locations.
2. Comments Activity: High-frequency commenters (social circle / collaborators) and conversation topics.
3. Likes & Engagement Metrics: Average likes, min/max engagement, and top-performing post themes.
4. Synthesizes engagement signals into actionable interest tags and collaborator nodes.
"""

from __future__ import annotations

import logging
import re
from typing import Any

logger = logging.getLogger(__name__)

# Keywords associated with common life events and activity types in tagged posts
_EVENT_KEYWORDS: dict[str, str] = {
    "hackathon": "💻 Tech / Hackathon",
    "conference": "🎤 Professional Conference",
    "summit": "🏢 Industry Summit",
    "meetup": "👥 Community Meetup",
    "convocation": "🎓 Academic Convocation",
    "graduation": "🎓 University Graduation",
    "wedding": "💍 Wedding / Celebration",
    "party": "🎉 Social Party",
    "concert": "🎵 Live Concert / Gig",
    "festival": "🎪 Music / Cultural Festival",
    "marathon": "🏃 Marathon / Race",
    "tournament": "🏆 Sports Tournament",
    "match": "🏏 Sports Match",
    "trek": "🏔️ Mountain Trek / Hike",
    "gym": "💪 Fitness / Workout Session",
    "shoot": "📸 Photoshoot / Media Production",
    "exhibition": "🎨 Art / Trade Exhibition",
}


def analyze_tagged_posts(
    tagged_posts: list[dict[str, Any]],
    target_username: str = "",
) -> dict[str, Any]:
    """
    Extracts events, frequent taggers (collaborators), and venue keywords from tagged posts.

    Args:
        tagged_posts: List of post objects where target is tagged.
                      Expected fields per item:
                      - author (str)
                      - caption (str)
                      - likes (int, optional)
                      - comments (int, optional)
                      - post_url (str, optional)
                      - location (str, optional)
                      - date (str, optional)
    """
    clean_target = target_username.strip().lower().lstrip("@")
    tagger_counts: dict[str, int] = {}
    detected_events: list[str] = []
    location_names: list[str] = []
    extracted_captions: list[str] = []

    for item in tagged_posts:
        author = str(item.get("author") or item.get("username", "")).strip().lstrip("@")
        if author and author.lower() != clean_target:
            tagger_counts[author] = tagger_counts.get(author, 0) + 1

        caption = str(item.get("caption", "")).strip()
        if caption:
            extracted_captions.append(caption)
            cap_lower = caption.lower()
            for kw, event_label in _EVENT_KEYWORDS.items():
                if kw in cap_lower and event_label not in detected_events:
                    detected_events.append(event_label)

        loc = item.get("location")
        if loc and isinstance(loc, str) and loc.strip():
            clean_loc = loc.strip()
            if clean_loc not in location_names:
                location_names.append(clean_loc)

    # Sort top taggers (collaborators) by frequency
    sorted_taggers = sorted(tagger_counts.items(), key=lambda x: x[1], reverse=True)
    frequent_collaborators = [
        {"username": uname, "tag_count": count}
        for uname, count in sorted_taggers[:10]
    ]

    return {
        "total_tagged_posts": len(tagged_posts),
        "frequent_collaborators": frequent_collaborators,
        "detected_events": detected_events,
        "locations": location_names[:10],
        "captions_sample": extracted_captions[:8],
        "raw_tagged_posts": tagged_posts,
    }


def analyze_comments_activity(
    comments_list: list[dict[str, Any]],
    target_username: str = "",
) -> dict[str, Any]:
    """
    Analyzes comments on target posts or target's comments.

    Args:
        comments_list: List of comment dicts.
                       Expected fields:
                       - author / username (str)
                       - text (str)
                       - post_id (str, optional)
    """
    clean_target = target_username.strip().lower().lstrip("@")
    commenter_counts: dict[str, int] = {}
    sample_texts: list[str] = []
    mentioned_handles: set[str] = set()

    for c in comments_list:
        uname = str(c.get("author") or c.get("username", "")).strip().lstrip("@")
        if uname and uname.lower() != clean_target:
            commenter_counts[uname] = commenter_counts.get(uname, 0) + 1

        text = str(c.get("text", "")).strip()
        if text:
            sample_texts.append(text)
            # Find @mentions in comments
            for h in re.findall(r"@([a-zA-Z0-9_\.]{3,30})", text):
                if h.lower() != clean_target:
                    mentioned_handles.add(h)

    sorted_commenters = sorted(commenter_counts.items(), key=lambda x: x[1], reverse=True)
    top_commenters = [
        {"username": u, "comment_count": cnt}
        for u, cnt in sorted_commenters[:10]
    ]

    return {
        "total_comments_parsed": len(comments_list),
        "top_commenters": top_commenters,
        "mentioned_handles": list(mentioned_handles)[:15],
        "sample_comments": sample_texts[:10],
        "mined_comments": comments_list,
    }


def analyze_likes_metrics(
    likes_data: list[int] | dict[str, Any],
) -> dict[str, Any]:
    """
    Calculates engagement metrics (min, max, avg, total) from post likes data.
    """
    if isinstance(likes_data, dict):
        return {
            "total_likes": likes_data.get("total_likes", 0),
            "avg_likes": likes_data.get("avg_likes", 0),
            "min_likes": likes_data.get("min_likes", 0),
            "max_likes": likes_data.get("max_likes", 0),
            "posts_audited": likes_data.get("posts_audited", 0),
        }

    if not isinstance(likes_data, list) or len(likes_data) == 0:
        return {
            "total_likes": 0,
            "avg_likes": 0,
            "min_likes": 0,
            "max_likes": 0,
            "posts_audited": 0,
        }

    clean_likes = [int(x) for x in likes_data if isinstance(x, (int, float)) and x >= 0]
    if not clean_likes:
        return {"total_likes": 0, "avg_likes": 0, "min_likes": 0, "max_likes": 0, "posts_audited": 0}

    total = sum(clean_likes)
    n = len(clean_likes)
    return {
        "total_likes": total,
        "avg_likes": int(total / n),
        "min_likes": min(clean_likes),
        "max_likes": max(clean_likes),
        "posts_audited": n,
    }


def synthesize_engagement_summary(
    username: str,
    tagged_analysis: dict[str, Any],
    comments_analysis: dict[str, Any],
    likes_metrics: dict[str, Any],
) -> dict[str, Any]:
    """
    Synthesizes the 3 engagement streams into a consolidated summary with UI markdown.
    """
    events = tagged_analysis.get("detected_events", [])
    collaborators = tagged_analysis.get("frequent_collaborators", [])
    commenters = comments_analysis.get("top_commenters", [])
    locations = tagged_analysis.get("locations", [])

    lines = [f"### 🤝 Engagement & Interactive Intelligence: `@{username}`\n"]

    # 1. Tagged Analysis Section
    total_tagged = tagged_analysis.get("total_tagged_posts", 0)
    lines.append(f"**🏷️ Tagged Posts & Photos ({total_tagged} detected):**")
    if events:
        lines.append(f"- **Identified Events / Venues:** {', '.join(events)}")
    if locations:
        lines.append(f"- **Tagged Geographies:** {', '.join(locations)}")
    if collaborators:
        collab_str = ", ".join(f"`@{c['username']}` ({c['tag_count']}x)" for c in collaborators[:5])
        lines.append(f"- **Frequent Taggers / Collaborators:** {collab_str}")
    if not (events or locations or collaborators):
        lines.append("- *No public tagged photos accessible or profile has tagged photos hidden.*")
    lines.append("")

    # 2. Comments & Inner Circle Section
    total_comments = comments_analysis.get("total_comments_parsed", 0)
    lines.append(f"**💬 Comments & Inner Social Circle ({total_comments} audited):**")
    if commenters:
        cmt_str = ", ".join(f"`@{c['username']}` ({c['comment_count']}x)" for c in commenters[:5])
        lines.append(f"- **Top Conversational Commenters:** {cmt_str}")
    mentioned = comments_analysis.get("mentioned_handles", [])
    if mentioned:
        lines.append(f"- **Frequently Mentioned Handles:** {', '.join(f'`@{h}`' for h in mentioned[:6])}")
    if not (commenters or mentioned):
        lines.append("- *No comments extracted from public post previews.*")
    lines.append("")

    # 3. Likes & Engagement Metrics
    posts_cnt = likes_metrics.get("posts_audited", 0)
    if posts_cnt > 0:
        lines.append("**❤️ Likes & Engagement Distribution:**")
        lines.append(
            f"- **Audited Posts:** {posts_cnt} | "
            f"**Total Likes:** {likes_metrics.get('total_likes', 0):,} | "
            f"**Average per Post:** {likes_metrics.get('avg_likes', 0):,} | "
            f"**Range:** {likes_metrics.get('min_likes', 0):,} – {likes_metrics.get('max_likes', 0):,} likes"
        )
        lines.append("")

    lines.append("💡 *Anonymous Viewers for Full Media:*")
    lines.append(f"- [Picuki Tagged Photos](https://www.picuki.com/profile/{username})")
    lines.append(f"- [Dumpor Archive](https://dumpor.io/v/{username})")

    return {
        "username": username,
        "tagged_analysis": tagged_analysis,
        "comments_analysis": comments_analysis,
        "likes_metrics": likes_metrics,
        "detected_events": events,
        "top_collaborators": [c["username"] for c in collaborators],
        "top_commenters": [c["username"] for c in commenters],
        "network_graph": build_d3_network_payload(
            target_username=username,
            tagged_posts=tagged_analysis.get("raw_tagged_posts"),
            mined_comments=comments_analysis.get("mined_comments"),
        ),
        "markdown": "\n".join(lines),
    }


def build_d3_network_payload(
    target_username: str,
    tagged_posts: list[dict[str, Any]] | None = None,
    mined_comments: list[dict[str, Any]] | None = None,
    followings: list[dict[str, Any]] | None = None,
    companions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Constructs a D3.js force-directed network graph payload:
    - Nodes: Target (center), Uploaders/Collaborators, Co-tagged peers, Commenters.
    - Links: Interaction type (tagged, commented, co-tagged, followed), weights.
    """
    clean_target = (target_username or "target").strip().lstrip("@").lower()
    nodes: dict[str, dict[str, Any]] = {}
    links: list[dict[str, Any]] = []

    # 1. Target Node
    nodes[clean_target] = {
        "id": clean_target,
        "label": f"@{clean_target}",
        "group": "target",
        "val": 24,
        "role": "Investigated Target",
    }

    # 2. Tagged Posts Uploaders & Co-tagged Peers
    for p in (tagged_posts or []):
        author = str(p.get("author") or p.get("uploader") or "").strip().lstrip("@").lower()
        if author and author != clean_target:
            if author not in nodes:
                nodes[author] = {
                    "id": author,
                    "label": f"@{author}",
                    "group": "collaborator",
                    "val": 16,
                    "role": "Post Uploader & Close Companion",
                    "interactions": 1,
                }
            else:
                nodes[author]["interactions"] = nodes[author].get("interactions", 1) + 1
                nodes[author]["val"] = min(22, nodes[author]["val"] + 2)

            links.append({
                "source": clean_target,
                "target": author,
                "type": "tagged_candid",
                "label": "Tagged in Post",
                "weight": 3,
            })

        for cotag in p.get("co_tagged_users") or p.get("tagged_users") or []:
            ct = str(cotag).strip().lstrip("@").lower()
            if ct and ct != clean_target and ct != author:
                if ct not in nodes:
                    nodes[ct] = {
                        "id": ct,
                        "label": f"@{ct}",
                        "group": "co_tagged",
                        "val": 12,
                        "role": "Co-Tagged Event Peer",
                        "interactions": 1,
                    }
                links.append({
                    "source": clean_target,
                    "target": ct,
                    "type": "co_tagged",
                    "label": "Co-Tagged Together",
                    "weight": 2,
                })

    # 3. Mined Outbound & Inbound Comments
    for c in (mined_comments or []):
        p_author = str(c.get("post_author") or "").strip().lstrip("@").lower()
        c_author = str(c.get("author") or "").strip().lstrip("@").lower()
        is_target = c.get("is_target", False)

        if is_target and p_author and p_author != clean_target:
            if p_author not in nodes:
                nodes[p_author] = {
                    "id": p_author,
                    "label": f"@{p_author}",
                    "group": "peer_commented",
                    "val": 15,
                    "role": "Target Actively Commented On",
                    "interactions": 1,
                }
            links.append({
                "source": clean_target,
                "target": p_author,
                "type": "outbound_comment",
                "label": "Target Commented",
                "weight": 3,
            })
        elif not is_target and c_author and c_author != clean_target:
            if c_author not in nodes:
                nodes[c_author] = {
                    "id": c_author,
                    "label": f"@{c_author}",
                    "group": "commenter",
                    "val": 13,
                    "role": "Commenter / Peer",
                    "interactions": 1,
                }
            links.append({
                "source": c_author,
                "target": clean_target,
                "type": "inbound_comment",
                "label": "Commented on Target",
                "weight": 2,
            })

    # 4. Companions from Chrono Timeline
    for comp in (companions or []):
        cu = str(comp.get("username") or "").strip().lstrip("@").lower()
        if cu and cu != clean_target and cu not in nodes:
            nodes[cu] = {
                "id": cu,
                "label": f"@{cu}",
                "group": "companion",
                "val": 12,
                "role": "Timeline Companion",
                "interactions": comp.get("count", 1),
            }
            links.append({
                "source": clean_target,
                "target": cu,
                "type": "timeline_tag",
                "label": "Timeline Tagged",
                "weight": 2,
            })

    # Deduplicate links
    dedup_links: list[dict[str, Any]] = []
    seen_links = set()
    for lk in links:
        key = f"{lk['source']}->{lk['target']}:{lk['type']}"
        if key not in seen_links:
            seen_links.add(key)
            dedup_links.append(lk)

    return {
        "nodes": list(nodes.values()),
        "links": dedup_links,
    }
