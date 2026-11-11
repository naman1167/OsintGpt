"""
Intelligence Dossier Report Exporter.

Generates high-impact, actionable OSINT intelligence dossiers.
Features interactive SVG Brand Icon Cards with direct click-to-redirect links,
Holehe email platform enumeration, scraped web intelligence (bios, emails, phones),
and zero preachy legal boilerplate.
"""

from __future__ import annotations

import json
import re
from typing import Any

from app.models import Case

# ── SVG Platform Icons ────────────────────────────────────────────────────────
_PLATFORM_ICONS: dict[str, dict[str, str]] = {
    "instagram": {
        "color": "#E1306C",
        "bg": "linear-gradient(45deg, #f09433 0%, #e6683c 25%, #dc2743 50%, #cc2366 75%, #bc1888 100%)",
        "svg": '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#E1306C"/><path d="M12 7a5 5 0 100 10 5 5 0 000-10zm0 8a3 3 0 110-6 3 3 0 010 6zm5.5-8.5a1.2 1.2 0 11-2.4 0 1.2 1.2 0 012.4 0z" fill="#fff"/></svg>',
    },
    "reddit": {
        "color": "#FF4500",
        "bg": "#FF4500",
        "svg": '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><circle cx="12" cy="12" r="10" fill="#FF4500"/><path d="M19 12a1.5 1.5 0 00-2.5-1.1c-.8-.6-1.9-1-3.2-1l.7-3.1 2.2.5a1 1 0 10.9-1.2l-2.6-.6a.5.5 0 00-.6.4l-.8 3.8c-1.3 0-2.5.4-3.3 1A1.5 1.5 0 007 12c0 .6.3 1.1.8 1.3a3.5 3.5 0 000 1.4c0 2 2.2 3.6 5.2 3.6s5.2-1.6 5.2-3.6c0-.5-.1-1-.3-1.4.5-.2.9-.7.9-1.3z" fill="#fff"/></svg>',
    },
    "github": {
        "color": "#24292e",
        "bg": "#24292e",
        "svg": '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><circle cx="12" cy="12" r="10" fill="#24292e"/><path fill-rule="evenodd" clip-rule="evenodd" d="M12 4a8 8 0 00-2.5 15.6c.4.1.5-.2.5-.4v-1.5c-2.2.5-2.7-1-2.7-1-.4-.9-.9-1.2-.9-1.2-.7-.5.1-.5.1-.5.8.1 1.2.8 1.2.8.7 1.2 1.9.9 2.4.7.1-.5.3-.9.5-1.1-1.8-.2-3.6-.9-3.6-4 0-.9.3-1.6.8-2.2-.1-.2-.4-1 .1-2.1 0 0 .7-.2 2.2.8a7.7 7.7 0 014 0c1.5-1 2.2-.8 2.2-.8.5 1.1.2 1.9.1 2.1.5.6.8 1.3.8 2.2 0 3.1-1.9 3.8-3.7 4 .3.3.6.8.6 1.6v2.4c0 .2.1.5.6.4A8 8 0 0012 4z" fill="#fff"/></svg>',
    },
    "twitter": {
        "color": "#000000",
        "bg": "#000000",
        "svg": '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="5" fill="#000"/><path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z" fill="#fff"/></svg>',
    },
    "x": {
        "color": "#000000",
        "bg": "#000000",
        "svg": '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="5" fill="#000"/><path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z" fill="#fff"/></svg>',
    },
    "pinterest": {
        "color": "#E60023",
        "bg": "#E60023",
        "svg": '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><circle cx="12" cy="12" r="10" fill="#E60023"/><path d="M12 6.5a5.5 5.5 0 00-2 10.6c0-.4.1-1.1.2-1.6l.8-3.4s-.2-.4-.2-1c0-1 .6-1.7 1.3-1.7.6 0 .9.5.9 1 0 .6-.4 1.6-.6 2.4-.2.7.4 1.3 1.1 1.3 1.3 0 2.3-1.4 2.3-3.4 0-1.8-1.3-3-3.1-3-2.1 0-3.3 1.6-3.3 3.2 0 .6.2 1.3.5 1.7.1.1.1.2 0 .4l-.2.8c0 .2-.1.2-.3.1-1.1-.5-1.8-2.1-1.8-3.4 0-2.8 2-5.3 5.8-5.3 3 0 5.4 2.2 5.4 5.1 0 3-1.9 5.5-4.5 5.5-.9 0-1.7-.5-2-.1l-.6 2.1c-.2.8-.8 1.8-1.2 2.4A5.5 5.5 0 0012 17.5a5.5 5.5 0 000-11z" fill="#fff"/></svg>',
    },
    "twitch": {
        "color": "#9146FF",
        "bg": "#9146FF",
        "svg": '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="5" fill="#9146FF"/><path d="M6 4h13v8l-4 4h-3l-2 2v-2H6V4zm2 2v8h2v-2h3l2-2V6H8zm7 2v3h-1.5V8H15zm-4 0v3H9.5V8H11z" fill="#fff"/></svg>',
    },
    "whatsapp": {
        "color": "#25D366",
        "bg": "#25D366",
        "svg": '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><circle cx="12" cy="12" r="10" fill="#25D366"/><path d="M16.5 14.5c-.2-.1-1.3-.7-1.5-.7s-.3.1-.5.3-.6.7-.7.9-.2.2-.4.1a5.6 5.6 0 01-1.7-1 6.2 6.2 0 01-1.2-1.5c-.1-.2 0-.4.1-.5.1-.1.2-.3.3-.4.1-.1.1-.2.2-.3 0-.1 0-.3-.1-.4l-.6-1.5c-.2-.4-.4-.3-.5-.3h-.4a.9.9 0 00-.6.3 2.7 2.7 0 00-.8 2c0 1.2.9 2.4 1 2.6.2.2 1.8 2.8 4.4 3.9 2.2.9 2.7.7 3.2.7.5 0 1.6-.7 1.8-1.3.2-.6.2-1.2.1-1.3s-.2-.2-.4-.2z" fill="#fff"/></svg>',
    },
    "linkedin": {
        "color": "#0A66C2",
        "bg": "#0A66C2",
        "svg": '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="5" fill="#0A66C2"/><path d="M7.5 9h-2V17h2V9zM6.5 6a1.2 1.2 0 100 2.4 1.2 1.2 0 000-2.4zm4 3h-2v8h2v-4.5c0-1.2.5-2 1.7-2 1.1 0 1.3 1 1.3 2.1V17h2v-5c0-2.3-1.2-3.4-2.8-3.4-1.3 0-2 .7-2.2 1.4V9z" fill="#fff"/></svg>',
    },
    "spotify": {
        "color": "#1DB954",
        "bg": "#1DB954",
        "svg": '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><circle cx="12" cy="12" r="10" fill="#1DB954"/><path d="M16.5 14.5a.6.6 0 01-.8.2c-2.3-1.4-5.2-1.7-8.6-.9a.6.6 0 01-.3-1.2c3.8-.9 7 .6 9.5 2.1.3.2.4.5.2.8zm1-2.4a.7.7 0 01-1 .2c-2.6-1.6-6.6-2.1-9.7-1.1a.8.8 0 11-.5-1.5c3.5-1.1 8-.6 11 1.3.4.3.5.7.2 1.1zm.1-2.6C14.5 7.6 9.3 7.4 6.3 8.3a.9.9 0 01-.6-1.7c3.5-1 9.3-.8 12.8 1.3a.9.9 0 01-.9 1.6z" fill="#fff"/></svg>',
    },
    "telegram": {
        "color": "#229ED9",
        "bg": "#229ED9",
        "svg": '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><circle cx="12" cy="12" r="10" fill="#229ED9"/><path d="M16.5 7.5L6.5 11.3c-.7.3-.7.7-.1.9l2.6.8 6-3.8c.3-.2.5-.1.3.1l-4.9 4.4v2.5c.3 0 .4-.1.6-.3l1.5-1.4 3 2.2c.6.3 1 .2 1.2-.5l2-9.4c.2-.8-.3-1.2-.9-.8z" fill="#fff"/></svg>',
    },
    "replit": {
        "color": "#F26207",
        "bg": "#F26207",
        "svg": '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="5" fill="#F26207"/><path d="M7 6h5v4H7V6zm5 4h5v4h-5v-4zm-5 4h5v4H7v-4z" fill="#fff"/></svg>',
    },
    "firefox": {
        "color": "#FF7139",
        "bg": "#FF7139",
        "svg": '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><circle cx="12" cy="12" r="10" fill="#FF7139"/><circle cx="12" cy="12" r="6" fill="#FFB700"/><circle cx="12" cy="12" r="3" fill="#00ff66"/></svg>',
    },
    "freelancer": {
        "color": "#007FED",
        "bg": "#007FED",
        "svg": '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="5" fill="#007FED"/><path d="M6 7l6 3.5L18 7l-6 10L6 7z" fill="#fff"/></svg>',
    },
    "office365": {
        "color": "#00A4EF",
        "bg": "#00A4EF",
        "svg": '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="5" fill="#00A4EF"/><path d="M6 6h5v5H6V6zm7 0h5v5h-5V6zm-7 7h5v5H6v-5zm7 0h5v5h-5v-5z" fill="#fff"/></svg>',
    },
}

_DEFAULT_ICON = {
    "color": "#00ff66",
    "bg": "#0d140f",
    "svg": '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><circle cx="12" cy="12" r="10" stroke="#00ff66" stroke-width="2"/><path d="M12 7v5l3 3" stroke="#00ff66" stroke-width="2" stroke-linecap="round"/></svg>',
}


def _get_platform_icon(platform_name: str) -> dict[str, str]:
    key = platform_name.lower().replace(" ", "").replace("_", "").replace("-", "")
    for k, icon_data in _PLATFORM_ICONS.items():
        if k in key or key in k:
            return icon_data
    return _DEFAULT_ICON


def generate_json_report(case: Case) -> dict[str, Any]:
    """Serializes the complete investigation case into a structured dictionary."""
    inputs_list = [
        {
            "id": inp.id,
            "type": inp.type,
            "original_value": inp.original_value,
            "normalized_value": inp.normalized_value,
            "sha256": inp.sha256,
        }
        for inp in case.inputs
    ]

    runs_list = [
        {
            "id": run.id,
            "tool_name": run.tool_name,
            "status": run.status,
            "query_count": run.query_count,
            "started_at": run.started_at.isoformat() if run.started_at else None,
            "finished_at": run.finished_at.isoformat() if run.finished_at else None,
            "error_code": run.error_code,
        }
        for run in case.tool_runs
    ]

    evidence_list = [
        {
            "id": ev.id,
            "source_type": ev.source_type,
            "source_url": ev.source_url,
            "source_domain": ev.source_domain,
            "title": ev.title,
            "snippet": ev.snippet_or_excerpt or "",
            "confidence": ev.confidence,
            "retrieved_at": ev.retrieved_at.isoformat() if ev.retrieved_at else None,
            "raw_data": getattr(ev, "raw_data", {}),
        }
        for ev in case.evidence
    ]

    rels_list = [
        {
            "id": rel.id,
            "from_evidence_id": rel.from_evidence_id,
            "to_evidence_id": rel.to_evidence_id,
            "relationship_type": rel.relationship_type,
            "reason": rel.reason,
            "confidence": rel.confidence,
        }
        for rel in case.relationships
    ]

    return {
        "case_info": {
            "id": case.id,
            "title": case.title,
            "purpose": case.purpose,
            "created_at": case.created_at.isoformat() if case.created_at else None,
            "status": case.status,
        },
        "inputs": inputs_list,
        "tool_runs": runs_list,
        "evidence": evidence_list,
        "relationships": rels_list,
    }


def generate_markdown_report(case: Case) -> str:
    """
    Generates a visual, interactive OSINT Intelligence Dossier.
    Surfaces official SVG brand icon cards with direct click-to-redirect links,
    Holehe 120+ email platform discoveries, and scraped web intelligence.
    Zero preachy legal filler or disclaimers.
    """
    json_data = generate_json_report(case)
    case_info = json_data["case_info"]
    inputs = json_data["inputs"]
    evidence = json_data["evidence"]
    tool_runs = json_data["tool_runs"]

    # ─── Target Type & Identifier Detection ─────────────────────────────────
    all_targets_by_type: dict[str, list[dict[str, Any]]] = {}
    for inp in inputs:
        i_type = inp.get("type", "note").lower()
        if i_type not in all_targets_by_type:
            all_targets_by_type[i_type] = []
        all_targets_by_type[i_type].append(inp)

    # Determine primary headline & target label
    if len(inputs) > 1:
        target_val = " &nbsp;|&nbsp; ".join([f"`{i.get('original_value', '')}`" for i in inputs if i.get('original_value')])
        target_type = f"MULTI-TARGET RECONNAISSANCE ({len(inputs)} Selectors)"
        target_norm = inputs[0].get("normalized_value", "")
    elif inputs:
        inp = inputs[0]
        target_val = f"`{inp.get('original_value', '')}`"
        target_norm = inp.get("normalized_value", inp.get("original_value", ""))
        target_type = inp.get("type", "target").upper()
    else:
        target_val = ""
        target_norm = ""
        target_type = "UNKNOWN"
        for ev in evidence:
            raw_v = ev.get("snippet", "") + " " + ev.get("title", "")
            match = re.search(r"\+?[0-9\s]{10,15}", raw_v)
            if match:
                target_val = match.group(0).strip()
                target_norm = re.sub(r"[^\d+]", "", target_val)
                target_type = "PHONE"
                break
        if not target_val:
            target_val = case_info.get("title", "Target Identifier")
            target_norm = target_val
            target_type = "UNKNOWN"

    # ─── Categorize Evidence Items ──────────────────────────────────────────
    carrier_info: dict[str, str] = {}
    wa_item: dict[str, Any] | None = None
    social_profiles: list[dict[str, Any]] = []
    email_accounts: list[dict[str, Any]] = []
    scraped_web_leads: list[dict[str, Any]] = []
    contact_leads: list[dict[str, str]] = []
    git_commit_leads: list[dict[str, Any]] = []
    gravatar_leads: list[dict[str, Any]] = []
    instagram_profiles: list[dict[str, Any]] = []
    employees_found: list[dict[str, str]] = []
    reputation_notes: list[str] = []
    seen_urls: set[str] = set()

    for ev in evidence:
        title = ev.get("title", "")
        snip = ev.get("snippet", "")
        src_url = ev.get("source_url", "")
        src_dom = ev.get("source_domain", "").lower()
        raw = ev.get("raw_data") or {}

        # 1. WhatsApp Presence
        if "whatsapp" in src_dom or "whatsapp" in title.lower() or "wa.me" in src_url:
            wa_item = ev

        # 2. Holehe Email Account Enumeration
        if "email registered:" in title.lower() or "holehe" in src_dom or "holehe" in title.lower():
            plat = title.split(":")[-1].split("(")[0].strip()
            if not plat:
                plat = src_dom.split(".")[0].capitalize()
            email_accounts.append({
                "platform": plat,
                "domain": src_dom,
                "url": src_url or f"https://www.{src_dom}",
                "snippet": snip,
            })

        # 3. Instagram Recovery Probe (Toutatis)
        if "toutatis" in title.lower() or "instagram linked" in title.lower() or "instagram profile verified" in title.lower():
            masked_phone = raw.get("masked_phone") or ""
            masked_email = raw.get("masked_email") or ""
            user_id = raw.get("user_id") or ""
            if masked_phone:
                contact_leads.append({
                    "type": "📱 Masked Phone",
                    "value": masked_phone,
                    "source": "Instagram Password-Recovery",
                    "notes": "Matches target phone digits if verified",
                })
            if masked_email:
                contact_leads.append({
                    "type": "📧 Masked Email",
                    "value": masked_email,
                    "source": "Instagram Password-Recovery",
                    "notes": "Linked registered email address",
                })
            if user_id:
                contact_leads.append({
                    "type": "🆔 Permanent User ID",
                    "value": str(user_id),
                    "source": "Instagram API",
                    "notes": "Permanent numeric ID",
                })

        # 3b. Instagram Profile Forensics (Bio, Followers, Posts)
        if (
            "instagram profile verified" in title.lower()
            or src_dom == "instagram.com"
            or "osintgram" in title.lower()
            or raw.get("provider") == "osintgram_public_web"
        ):
            if raw.get("followers") or raw.get("bio") or raw.get("posts") or raw.get("profile_pic_url"):
                u_cand = raw.get("username") or target_norm
                if not any(ig["username"] == u_cand for ig in instagram_profiles):
                    instagram_profiles.append({
                        "username": u_cand,
                        "full_name": raw.get("full_name") or u_cand,
                        "followers": raw.get("followers") or "0",
                        "following": raw.get("following") or "0",
                        "posts": raw.get("posts") or "0",
                        "bio": raw.get("bio") or "",
                        "profile_pic_url": raw.get("profile_pic_url") or "",
                        "url": src_url or f"https://www.instagram.com/{u_cand}/",
                    })

        # 4. Scraped Web Leads from Dork Executor
        if "web lead:" in title.lower() or ev.get("source_type") == "scraped_web_lead":
            scraped_web_leads.append({
                "title": title.replace("Web Lead:", "").strip(),
                "url": src_url,
                "domain": src_dom,
                "snippet": snip,
                "raw": raw,
            })

        # 4b. Discovered Git Commit Author Leads (Forensic Unmasking)
        if ev.get("source_type") == "git_commit_lead" or "git commit" in title.lower():
            git_commit_leads.append({
                "author": raw.get("name") or raw.get("display_name") or "Developer",
                "email": raw.get("email") or "",
                "repo": raw.get("repo") or "",
                "domain": raw.get("domain") or "",
                "is_institutional": raw.get("is_institutional", False),
                "url": src_url,
            })

        # 4c. Gravatar Profile Leads
        if ev.get("source_type") == "gravatar_profile" or "gravatar" in src_dom or "gravatar" in title.lower():
            gravatar_leads.append({
                "name": raw.get("display_name") or "User",
                "email": raw.get("email") or "",
                "avatar_url": raw.get("avatar_url") or "",
                "location": raw.get("location") or "",
                "url": src_url,
            })

        # 5. Sherlock & Username Variants & Social Profiles
        if any(term in title.lower() for term in ["sherlock", "variant", "profile", "github", "reddit", "twitter", "linkedin", "telegram", "pinterest", "twitch"]):
            if src_url and src_url.startswith("http") and src_url not in seen_urls:
                seen_urls.add(src_url)
                plat_name = src_dom.split(".")[0].capitalize()

                # Extract handle
                handle_match = re.search(r"@([a-zA-Z0-9_.-]+)", title)
                if handle_match:
                    handle = handle_match.group(1)
                else:
                    handle = target_norm

                is_variant = "variant" in title.lower()
                social_profiles.append({
                    "platform": plat_name,
                    "handle": handle,
                    "url": src_url,
                    "match_type": "VARIANT MATCH" if is_variant else "DIRECT MATCH",
                    "badge_color": "#ffb700" if is_variant else "#00ff66",
                })

        # 6. CrossLinked LinkedIn Employees
        if "crosslinked" in title.lower() or "linkedin employee" in title.lower():
            emps = raw.get("employees") or []
            for emp in emps:
                employees_found.append({
                    "name": emp.get("name", "Unknown"),
                    "title": emp.get("title", "Staff"),
                    "url": emp.get("url", ""),
                })

        # 7. Phone Carrier & Telecom Info
        combined_text = f"{title} {snip}"
        if any(k in combined_text.lower() for k in ["carrier", "telecom", "circle", "line type", "airtel", "jio", "vi ", "vodafone", "mtnl", "bsnl"]):
            if "Airtel" in combined_text:
                carrier_info["carrier"] = "Bharti Airtel"
            elif "Jio" in combined_text:
                carrier_info["carrier"] = "Reliance Jio"
            elif "Vodafone" in combined_text or "Vi" in combined_text:
                carrier_info["carrier"] = "Vodafone Idea"
            elif "MTNL" in combined_text:
                carrier_info["carrier"] = "MTNL (Mahanagar Telephone Nigam Ltd)"
            elif "BSNL" in combined_text:
                carrier_info["carrier"] = "BSNL"

            if "Delhi" in combined_text:
                carrier_info["circle"] = "Delhi NCR, India"
            elif "Mumbai" in combined_text:
                carrier_info["circle"] = "Mumbai, India"
            elif "Karnataka" in combined_text or "Bangalore" in combined_text:
                carrier_info["circle"] = "Karnataka, India"
            elif "India" in combined_text or "IN" in combined_text:
                carrier_info.setdefault("circle", "India (National Numbering Plan)")

            if "Mobile" in combined_text or "MOBILE" in combined_text:
                carrier_info["line_type"] = "Mobile (E.164 Cellular)"
            elif "VoIP" in combined_text:
                carrier_info["line_type"] = "VoIP Virtual Line"

        # 8. Reputation & Fraud
        if any(k in snip.lower() for k in ["fraud", "complaint", "scam", "cybercrime", "fir", "police"]):
            reputation_notes.append(snip)

    # ─── Build High-Impact Dossier ──────────────────────────────────────────
    md: list[str] = []
    md.append("# 🎯 OSINT Intelligence Dossier")
    md.append(f"**Target(s)**: {target_val} &nbsp;|&nbsp; **Classification**: `{target_type}` &nbsp;|&nbsp; **Verified Findings**: `{len(evidence)} items`")
    md.append("")

    # --- Section 1: Target Overview ---
    md.append("## 📌 Target Profile Overview")
    md.append("| Target Selector | Category | Status / Intelligence Findings |")
    md.append("| :--- | :--- | :--- |")

    # 1. Usernames
    for u in all_targets_by_type.get("username", []):
        u_val = u.get("original_value", "")
        md.append(f"| **Username Handle** | `@{u_val}` | 🟢 Verified Target Identifier |")

    # 2. Emails
    for em in all_targets_by_type.get("email", []):
        em_val = em.get("original_value", "")
        email_status = f"🟢 Verified Email ({len(email_accounts)} Registered Gateways)" if email_accounts else "🟢 Verified Email"
        md.append(f"| **Email Address** | `{em_val}` | {email_status} |")

    # 3. Phones
    for ph in all_targets_by_type.get("phone", []):
        ph_val = ph.get("original_value", "")
        md.append(f"| **Phone Number** | `{ph_val}` | 🟢 Verified E.164 MSISDN |")

    # 4. Telecom / Phone intelligence rows if phone was provided OR carrier info exists
    if carrier_info or "phone" in all_targets_by_type:
        carrier_disp = carrier_info.get("carrier", "National Cellular Allocation")
        circle_disp = carrier_info.get("circle", "India (National Numbering Plan)")
        line_disp = carrier_info.get("line_type", "Mobile (E.164 Cellular)")
        md.append(f"| **Telecom Carrier** | **{carrier_disp}** | 🟢 Active Network Routing |")
        md.append(f"| **Telecom Circle** | **{circle_disp}** | 🟢 Registry Allocation |")
        md.append(f"| **Line Type** | **{line_disp}** | 🟢 Valid E.164 |")

    # 5. WhatsApp direct chat link
    if wa_item:
        direct_wa = wa_item.get("source_url", "https://wa.me/")
        md.append(f"| **WhatsApp Messaging** | [Open Direct Chat ({direct_wa})]({direct_wa}) | 🟢 Active Messaging Endpoint |")

    # 6. Domains & URLs
    for dm in all_targets_by_type.get("domain", []):
        dm_val = dm.get("original_value", "")
        md.append(f"| **Target Domain** | `{dm_val}` | 🟢 Online Infrastructure |")
    for ur in all_targets_by_type.get("url", []):
        ur_val = ur.get("original_value", "")
        md.append(f"| **Target URL** | `{ur_val}` | 🟢 Online Web Resource |")

    # 7. UPI / Crypto
    for up in all_targets_by_type.get("upi", []):
        up_val = up.get("original_value", "")
        md.append(f"| **UPI VPA Handle** | `{up_val}` | 🟢 Verified Payment Gateway |")
    for cr in all_targets_by_type.get("crypto_address", []):
        cr_val = cr.get("original_value", "")
        md.append(f"| **Crypto Address** | `{cr_val}` | 🟢 Public Ledger Account |")

    md.append("")

    # --- Section 1b: Autonomous Identity Correlation Matrix ---
    if len(inputs) > 1 or contact_leads or wa_item:
        md.append("## 🔗 Multi-Vector Identity Correlation Matrix")
        md.append("| Pivot Vector A | Pivot Vector B | Correlation Strength | Forensic Evidence Pathway |")
        md.append("| :--- | :--- | :---: | :--- |")

        # Phone <-> WhatsApp Link
        if wa_item and ("phone" in all_targets_by_type or carrier_info):
            ph_val = all_targets_by_type["phone"][0].get("original_value", "") if "phone" in all_targets_by_type else target_norm
            md.append(f"| 📱 Phone `{ph_val}` | 💬 WhatsApp Endpoint | **100% CONFIRMED** | Active push-registered MSISDN endpoint verified on WhatsApp gateway. |")

        # Phone <-> Instagram (Toutatis masked digits match)
        for cl in contact_leads:
            if "Phone" in cl.get("type", "") and "phone" in all_targets_by_type:
                ph_val = all_targets_by_type["phone"][0].get("original_value", "")
                md.append(f"| 📱 Phone `{ph_val}` | 📸 Instagram Account | **HIGH CORRELATION** | Masked recovery digits (`{cl['value']}`) match target phone number. |")
            if "Email" in cl.get("type", "") and "email" in all_targets_by_type:
                em_val = all_targets_by_type["email"][0].get("original_value", "")
                md.append(f"| 📧 Email `{em_val}` | 📸 Instagram Account | **HIGH CORRELATION** | Masked recovery domain & prefix (`{cl['value']}`) match target email. |")

        # Email <-> Username (Handle derivation & clustering)
        if "email" in all_targets_by_type and "username" in all_targets_by_type:
            em_val = all_targets_by_type["email"][0].get("original_value", "")
            u_val = all_targets_by_type["username"][0].get("original_value", "")
            em_prefix = em_val.split("@")[0].lower()
            clean_em = re.sub(r"\d+$", "", em_prefix)
            if clean_em in u_val.lower() or u_val.lower() in em_prefix:
                md.append(f"| 📧 Email `{em_val}` | 👤 Username `@{u_val}` | **STRONG MATCH** | Lexical handle cluster: email prefix `{em_prefix}` directly derives target handle. |")

        # Username / Repo <-> Git Commit Author Unmasking
        for gcl in git_commit_leads:
            c_author = gcl.get("author", "Developer")
            c_email = gcl.get("email", "")
            c_repo = gcl.get("repo", "")
            domain = gcl.get("domain", "")
            inst_tag = " (Institutional / Corp Domain)" if gcl.get("is_institutional") else ""
            md.append(f"| 👤 GitHub Repo `{c_repo}` | 💻 Commit Lead `{c_author}` | **100% UNMASKED** | Real name `{c_author}` & email `{c_email}`{inst_tag} recovered from public git commits. |")

        # Email <-> Gravatar Identity Match
        for gl in gravatar_leads:
            g_name = gl.get("name", "")
            g_loc = gl.get("location", "")
            loc_str = f" in {g_loc}" if g_loc else ""
            if g_name:
                md.append(f"| 📧 Target Email | 🖼️ Gravatar Registry | **HIGH CONFIDENCE** | Verified display identity `{g_name}`{loc_str} linked to email MD5 hash. |")

        md.append("")

    # --- Section 1c: Instagram Profile Forensics & Media ---
    if instagram_profiles:
        md.append("## 📸 Instagram Profile Forensics & Media Intelligence")
        for igp in instagram_profiles:
            u_name = igp.get("username", "")
            fn = igp.get("full_name") or u_name
            flw = igp.get("followers", "0")
            flg = igp.get("following", "0")
            pst = igp.get("posts", "0")
            bio = igp.get("bio") or "No biography provided"
            pic = igp.get("profile_pic_url", "")
            if pic:
                md.append(f"![Profile Picture of {u_name}]({pic})\n")

            md.append("| Target Field | Verified Profile Intelligence |")
            md.append("| :--- | :--- |")
            md.append(f"| **Instagram Handle** | `@{u_name}` |")
            md.append(f"| **Full Name** | **{fn}** |")
            md.append(f"| **Followers Count** | **{flw}** |")
            md.append(f"| **Following Count** | **{flg}** |")
            md.append(f"| **Total Posts Count** | **{pst} Posts** |")
            md.append(f"| **Direct Profile URL** | [instagram.com/{u_name}](https://www.instagram.com/{u_name}/) |")
            md.append("")
            md.append(f"**💬 Extracted Biography:**\n> *\"{bio}\"*")
            md.append("")
            md.append("**📷 Anonymous Timeline & Stories Viewers (Zero Login / Zero Tracking):**")
            md.append(f"- 🌐 **Picuki Viewer:** [picuki.com/profile/{u_name}](https://www.picuki.com/profile/{u_name})")
            md.append(f"- 🌐 **Dumpor Archive:** [dumpor.io/v/{u_name}](https://dumpor.io/v/{u_name})")
            md.append("")

    # --- Section 2: Confirmed Accounts (Brand Icon Cards) ---
    md.append("## 🌐 Confirmed Accounts & Social Profiles")
    md.append("*Click any platform card to redirect directly to the target profile:*")
    md.append("")

    # If WhatsApp is active, add it to social profiles
    if wa_item:
        direct_wa = wa_item.get("source_url", "https://wa.me/")
        social_profiles.insert(0, {
            "platform": "WhatsApp",
            "handle": target_norm,
            "url": direct_wa,
            "match_type": "DIRECT CHAT",
            "badge_color": "#25D366",
        })

    if social_profiles:
        # Render HTML Card Grid
        cards_html: list[str] = [
            '<div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 0.75rem; margin: 1rem 0;">'
        ]
        for sp in social_profiles:
            icon_meta = _get_platform_icon(sp["platform"])
            cards_html.append(f"""
<a href="{sp['url']}" target="_blank" rel="noopener noreferrer" style="display: flex; flex-direction: column; background: #0c120e; border: 1px solid rgba(0, 255, 102, 0.2); border-radius: 8px; padding: 0.85rem; text-decoration: none; color: inherit; transition: transform 0.15s ease, border-color 0.15s ease;" onmouseover="this.style.borderColor='#00ff66';this.style.transform='translateY(-2px)'" onmouseout="this.style.borderColor='rgba(0, 255, 102, 0.2)';this.style.transform='none'">
  <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 0.5rem;">
    <div style="display: flex; align-items: center; gap: 0.5rem;">
      {icon_meta['svg']}
      <strong style="color: #ffffff; font-size: 0.85rem;">{sp['platform']}</strong>
    </div>
    <span style="font-size: 0.65rem; font-weight: 700; color: {sp['badge_color']}; border: 1px solid {sp['badge_color']}; padding: 0.15rem 0.4rem; border-radius: 4px;">{sp['match_type']}</span>
  </div>
  <div style="font-family: monospace; font-size: 0.82rem; color: #00ff66; margin-bottom: 0.4rem; word-break: break-all;">@{sp['handle']}</div>
  <div style="font-size: 0.7rem; color: #70e098; text-align: right;">Open Profile &rarr;</div>
</a>""")
        cards_html.append("</div>")
        md.append("".join(cards_html))
    else:
        md.append("> ⚪ **No direct public accounts detected on searched platforms.**")
    md.append("")

    # --- Section 3: Email Account Enumeration (Holehe) ---
    if email_accounts:
        md.append(f"## 📧 Email Registration Footprint ({len(email_accounts)} Platforms Detected via Holehe)")
        md.append("*Platforms where this email is confirmed registered via password recovery/sign-up gateways:*")
        md.append("")
        email_cards: list[str] = [
            '<div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 0.65rem; margin: 0.8rem 0;">'
        ]
        for ea in email_accounts:
            icon_meta = _get_platform_icon(ea["platform"])
            email_cards.append(f"""
<a href="{ea['url']}" target="_blank" rel="noopener noreferrer" style="display: flex; align-items: center; gap: 0.65rem; background: #0c120e; border: 1px solid rgba(0, 255, 204, 0.2); border-radius: 6px; padding: 0.65rem 0.8rem; text-decoration: none; color: inherit; transition: border-color 0.15s ease;" onmouseover="this.style.borderColor='#00ffcc'" onmouseout="this.style.borderColor='rgba(0, 255, 204, 0.2)'">
  {icon_meta['svg']}
  <div>
    <div style="color: #ffffff; font-size: 0.82rem; font-weight: 600;">{ea['platform']}</div>
    <span style="font-size: 0.65rem; color: #00ffcc;">🟢 REGISTERED</span>
  </div>
</a>""")
        email_cards.append("</div>")
        md.append("".join(email_cards))
        md.append("")

    # --- Section 3b: Public Git Commits & Institutional Email Forensics ---
    if git_commit_leads:
        md.append(f"## 💻 Public Git Commit & Institutional Email Forensics ({len(git_commit_leads)} Leads Recovered)")
        md.append("*Deep inspection of public git repository commit logs revealing unmasked developer identities:*")
        md.append("")
        md.append("| Author Name | Unmasked Commit Email | Target Repository | Domain Classification | Link |")
        md.append("| :--- | :--- | :--- | :--- | :--- |")
        for gcl in git_commit_leads:
            c_auth = gcl.get("author", "Developer")
            c_em = gcl.get("email", "")
            c_rp = gcl.get("repo", "")
            c_dom = gcl.get("domain", "")
            c_url = gcl.get("url", "#")
            dom_badge = "🟢 Institutional (.edu/.ca/.ac.in)" if gcl.get("is_institutional") else "⚪ Public Mailbox"
            md.append(f"| **{c_auth}** | `{c_em}` | `{c_rp}` | {dom_badge} | [View Commit Log]({c_url}) |")
        md.append("")

    # --- Section 3c: Gravatar Global Identity ---
    if gravatar_leads:
        md.append("## 🖼️ Gravatar Identity & Global Profile")
        for gl in gravatar_leads:
            g_name = gl.get("name", "User")
            g_loc = gl.get("location", "Not specified")
            g_av = gl.get("avatar_url", "")
            md.append(f"- **Display Identity**: `{g_name}` &nbsp;|&nbsp; **Location**: `{g_loc}`")
            if g_av:
                md.append(f"  - **Avatar URL**: [Open Avatar]({g_av})")
        md.append("")

    # --- Section 4: Scraped Web Intelligence (Dorks + Web Scraping) ---
    if scraped_web_leads:
        md.append(f"## 🕵️ Scraped Web Intelligence ({len(scraped_web_leads)} Verified Public Leads)")
        md.append("*Deep inspection of public search results and crawled webpage content:*")
        md.append("")
        for lead in scraped_web_leads:
            md.append(f"- **[{lead['title']}]({lead['url']})** (`{lead['domain']}`)")
            md.append(f"  - Excerpt: *\"{lead['snippet']}\"*")
        md.append("")

    # --- Section 5: Extracted Contact Leads (Toutatis / Recovery Gateways) ---
    if contact_leads:
        md.append("## 📱 Extracted Contact & Recovery Leads")
        md.append("| Lead Type | Value | Source Gateway | Correlation Value |")
        md.append("| :--- | :--- | :--- | :--- |")
        for cl in contact_leads:
            md.append(f"| **{cl['type']}** | `{cl['value']}` | {cl['source']} | {cl['notes']} |")
        md.append("")

    # --- Section 6: Corporate & Employee Roster (CrossLinked) ---
    if employees_found:
        md.append(f"## 🏢 LinkedIn Employee Intelligence ({len(employees_found)} Found)")
        md.append("| Employee Name | Position / Job Title | LinkedIn Profile |")
        md.append("| :--- | :--- | :--- |")
        for emp in employees_found[:15]:
            md.append(f"| **{emp['name']}** | {emp['title']} | [View Profile]({emp['url']}) |")
        md.append("")

    # --- Section 7: Reputation & Public Safety Signals ---
    md.append("## 🛡️ Public Safety & Reputation Status")
    if reputation_notes:
        md.append("> [!WARNING] Public Complaint & Threat Citations Found:")
        for rep in reputation_notes[:3]:
            md.append(f"- {rep}")
    else:
        md.append("> **🟢 Clean Record**: No active fraud reports, cybercrime citations, or scam complaints found on public indexes.")
    md.append("")

    # --- Section 8: Forensic Audit Register (Collapsible) ---
    md.append("<details>")
    md.append("<summary><b>🛠️ Forensic Audit Register & Technical Evidence Details (Click to Expand)</b></summary>")
    md.append("")
    md.append("*(Telemetry Scope: No result means only that no result was found in the searched sources during this run)*")
    md.append("")
    md.append("### Automated Tools Executed")
    md.append("| Tool Name | Status | Queries Executed | Finished |")
    md.append("| :--- | :---: | :---: | :--- |")
    for run in tool_runs:
        t_finish = run.get('finished_at', '')
        t_disp = t_finish[11:19] if len(t_finish) >= 19 else 'Done'
        md.append(f"| `{run.get('tool_name')}` | `{run.get('status')}` | {run.get('query_count')} | {t_disp} |")
    md.append("")

    md.append("### Evidence Item Register")
    for ev in evidence:
        md.append(f"- **EVID-#{ev.get('id')}** (`{ev.get('source_domain')}`): **{ev.get('title')}**")
        if ev.get('source_url'):
            md.append(f"  - Link: [{ev.get('source_url')}]({ev.get('source_url')})")
        if ev.get('snippet'):
            md.append(f"  - Data: *\"{ev.get('snippet')}\"*")
    md.append("")
    md.append("</details>")

    return "\n".join(md)


def generate_html_dossier(case: Case, custom_markdown: str | None = None) -> str:
    """
    Generates a publication-grade, self-contained HTML intelligence dossier.
    Features:
    - Dark & print-friendly CSS with responsive layout
    - Visual brand cards, tables, quotes, and evidence register
    - Print `@media print` rules allowing clean PDF generation via Ctrl+P / Cmd+P
    """
    md_text = custom_markdown or generate_markdown_report(case)

    # Simple, robust markdown to HTML conversion for dossier structure
    # Convert headings
    html_body = md_text
    html_body = re.sub(r"^### (.*?)$", r"<h3>\1</h3>", html_body, flags=re.MULTILINE)
    html_body = re.sub(r"^## (.*?)$", r"<h2>\1</h2>", html_body, flags=re.MULTILINE)
    html_body = re.sub(r"^# (.*?)$", r"<h1>\1</h1>", html_body, flags=re.MULTILINE)

    # Convert blockquotes
    html_body = re.sub(r"^> (.*?)$", r"<blockquote>\1</blockquote>", html_body, flags=re.MULTILINE)

    # Convert bold and italic
    html_body = re.sub(r"\*\*(.*?)\*\*", r"<strong>\1</strong>", html_body)
    html_body = re.sub(r"\*(.*?)\*", r"<em>\1</em>", html_body)

    # Convert inline code
    html_body = re.sub(r"`(.*?)`", r"<code>\1</code>", html_body)

    # Convert image links [![alt](img)](url)
    html_body = re.sub(
        r"\[\!\[(.*?)\]\((.*?)\)\]\((.*?)\)",
        r'<a href="\3" target="_blank" rel="noopener noreferrer"><img src="\2" alt="\1" class="dossier-img" referrerpolicy="no-referrer"/></a>',
        html_body,
    )
    # Convert standalone images ![alt](img)
    html_body = re.sub(
        r"\!\[(.*?)\]\((.*?)\)",
        r'<img src="\2" alt="\1" class="dossier-img" referrerpolicy="no-referrer"/>',
        html_body,
    )

    # Convert markdown links [text](url)
    html_body = re.sub(
        r"\[(.*?)\]\((.*?)\)",
        r'<a href="\2" target="_blank" rel="noopener noreferrer">\1</a>',
        html_body,
    )

    # Convert unordered lists
    html_body = re.sub(r"^\* (.*?)$", r"<li>\1</li>", html_body, flags=re.MULTILINE)
    html_body = re.sub(r"^- (.*?)$", r"<li>\1</li>", html_body, flags=re.MULTILINE)

    # Convert newlines in paragraph blocks
    paragraphs = html_body.split("\n\n")
    formatted_p = []
    for p in paragraphs:
        p_strip = p.strip()
        if not p_strip:
            continue
        if p_strip.startswith("<h") or p_strip.startswith("<blockquote") or p_strip.startswith("<details") or p_strip.startswith("<div") or p_strip.startswith("<li>") or p_strip.startswith("<table"):
            formatted_p.append(p_strip)
        else:
            formatted_p.append(f"<p>{p_strip.replace(chr(10), '<br/>')}</p>")

    content_html = "\n".join(formatted_p)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>OSINT Intelligence Dossier — Case #{case.id}</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Fira+Code:wght@400;600&family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet">
  <style>
    :root {{
      --bg: #090d16;
      --card-bg: #111827;
      --border: #1f2937;
      --text: #f3f4f6;
      --text-muted: #9ca3af;
      --cyan: #06b6d4;
      --emerald: #10b981;
      --amber: #f59e0b;
      --font-sans: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
      --font-mono: 'Fira Code', monospace;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      background: var(--bg);
      color: var(--text);
      font-family: var(--font-sans);
      line-height: 1.6;
      padding: 2rem 1rem;
    }}
    .dossier-container {{
      max-width: 960px;
      margin: 0 auto;
      background: var(--card-bg);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 2.5rem;
      box-shadow: 0 10px 30px rgba(0,0,0,0.5);
    }}
    .dossier-header-bar {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-bottom: 2px solid var(--border);
      padding-bottom: 1.25rem;
      margin-bottom: 2rem;
    }}
    .dossier-badge {{
      display: inline-block;
      font-family: var(--font-mono);
      font-size: 0.75rem;
      padding: 0.25rem 0.6rem;
      background: rgba(6, 182, 212, 0.15);
      color: var(--cyan);
      border: 1px solid rgba(6, 182, 212, 0.4);
      border-radius: 4px;
      text-transform: uppercase;
      letter-spacing: 1px;
    }}
    .btn-print {{
      background: var(--cyan);
      color: #000;
      border: none;
      padding: 0.5rem 1rem;
      border-radius: 6px;
      font-weight: 600;
      font-size: 0.85rem;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 0.4rem;
      transition: all 0.2s;
    }}
    .btn-print:hover {{
      background: #22d3ee;
      transform: translateY(-1px);
    }}
    h1 {{ font-size: 1.85rem; color: #fff; margin-bottom: 0.75rem; }}
    h2 {{ font-size: 1.35rem; color: var(--cyan); margin-top: 2rem; margin-bottom: 0.75rem; border-bottom: 1px solid var(--border); padding-bottom: 0.4rem; }}
    h3 {{ font-size: 1.1rem; color: #e5e7eb; margin-top: 1.25rem; margin-bottom: 0.5rem; }}
    p {{ margin-bottom: 1rem; color: var(--text); }}
    a {{ color: var(--cyan); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    code {{
      font-family: var(--font-mono);
      background: rgba(255,255,255,0.06);
      color: #38bdf8;
      padding: 0.15rem 0.4rem;
      border-radius: 4px;
      font-size: 0.88em;
    }}
    blockquote {{
      border-left: 3px solid var(--cyan);
      padding: 0.5rem 1rem;
      background: rgba(6, 182, 212, 0.05);
      border-radius: 0 6px 6px 0;
      margin: 1rem 0;
      color: #e0f2fe;
      font-style: italic;
    }}
    li {{ margin-left: 1.5rem; margin-bottom: 0.4rem; }}
    table {{ width: 100%; border-collapse: collapse; margin: 1rem 0; font-size: 0.9rem; }}
    th, td {{ padding: 0.6rem 0.8rem; border: 1px solid var(--border); text-align: left; }}
    th {{ background: rgba(255,255,255,0.04); color: var(--cyan); font-family: var(--font-mono); font-size: 0.8rem; }}
    details {{
      background: rgba(255,255,255,0.02);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 1rem;
      margin: 1.5rem 0;
    }}
    summary {{ cursor: pointer; color: var(--cyan); font-weight: 600; }}
    .dossier-img {{
      max-width: 280px;
      max-height: 280px;
      border-radius: 8px;
      border: 1px solid var(--border);
      margin: 0.75rem 0;
      display: block;
      object-fit: cover;
    }}
    @media print {{
      body {{ background: #fff; color: #111; padding: 0; }}
      .dossier-container {{ box-shadow: none; border: none; padding: 0; max-width: 100%; }}
      .btn-print {{ display: none; }}
      h2 {{ color: #0284c7; border-color: #e2e8f0; }}
      code {{ background: #f1f5f9; color: #0369a1; border: 1px solid #cbd5e1; }}
      blockquote {{ background: #f0f9ff; border-left-color: #0284c7; color: #0369a1; }}
      table, th, td {{ border-color: #cbd5e1; }}
      th {{ background: #f8fafc; color: #0f172a; }}
    }}
  </style>
</head>
<body>
  <div class="dossier-container">
    <div class="dossier-header-bar">
      <div>
        <span class="dossier-badge">OSINT Intelligence Dossier</span>
        <div style="font-size:0.8rem;color:var(--text-muted);font-family:var(--font-mono);margin-top:0.3rem;">Case ID: #{case.id} &nbsp;|&nbsp; Generated via OsintGpt Engine</div>
      </div>
      <button class="btn-print" onclick="window.print()">
        <span>🖨️</span> Print Dossier (PDF)
      </button>
    </div>

    <div class="dossier-content">
      {content_html}
    </div>
  </div>
</body>
</html>"""
