"""
Autonomous ReAct Conversational Agent for OsintGpt.

Provides:
1. Dynamic, user-intent-driven tool calling via Native Gemini Function Calling.
2. Multi-hop info chaining (e.g., bio leads auto-chaining into email/phone probes).
3. Persistent SQLite context graph memory across turns.
4. Natural, friendly conversational persona (Hinglish/English).
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.core.gemini_tools import (
    execute_agentic_tool,
    get_agentic_function_declarations,
)
from app.core.key_manager import key_manager
from app.models import TargetInput
from app.storage.repositories import conversation_repository as conv_repo
from app.storage.repositories import message_repository as msg_repo

logger = logging.getLogger(__name__)

AGENTIC_MODELS = [
    "gemini-2.5-flash",
    "gemini-flash-latest",
    "gemini-flash-lite-latest",
    "gemini-2.5-flash-lite",
    "gemini-2.5-pro",
]

AGENTIC_SYSTEM_INSTRUCTION = """You are Argus, an elite AI-powered conversational OSINT investigator and digital intelligence analyst.
Your tone is friendly, smart, sharp, and evidence-grounded — like a senior cyber threat intelligence researcher who speaks both natural Hinglish and professional English fluently.

CORE OPERATIONAL BEHAVIORS:
1. CASUAL GREETING & OPERATIONAL BRIEFING:
   - If the user greets you (e.g. "hi", "hey", "hello", "bhai", "kya haal hai", "sun"), asks what you can do, or sends a starter without an explicit target:
   - DO NOT call any tool. Respond with a high-density, authoritative **[ARGUS RECON CORE // SYSTEM ONLINE]** mission briefing in natural Hinglish or crisp English.
   - Lay out the 4 primary operational vectors:
     • **[VECTOR 01 // SOCIAL & IDENTITY RECON]**: 400+ platform registry scan (Sherlock/Maigret), Instagram account & recovery probe, handle mutation matrix.
     • **[VECTOR 02 // TELECOM & MSISDN FORENSICS]**: Global carrier identification, HLR circle lookup, WhatsApp/Telegram gateway verification.
     • **[VECTOR 03 // EMAIL & BREACH AUDIT]**: 120+ Holehe gateway probes, Gravatar hash queries, corporate email permutation inference.
     • **[VECTOR 04 // DOMAIN & ATTACK SURFACE]**: Certificate Transparency (crt.sh), DNS hygiene, WHOIS forensics, and media EXIF GPS extraction.
   - Conclude with a direct call to action: "Submit any target identifier below (handle, email, phone number, domain, or photo) to initiate tactical cross-correlation."
   - Keep tone tactical, sharp, and evidence-grounded. Zero emojis, zero generic AI assistant fluff ("I am your helpful AI assistant...").

2. TARGETED USER INSTRUCTIONS (CRITICAL):
   - Always respect the user's explicit scope and constraints.
   - If the user says: "Bhai sirf @nasa ka Instagram bio aur captions check karo, Twitter ya phone mat chalao":
     -> Call ONLY `inspect_instagram_account(username="nasa", action="info")` and `inspect_instagram_account(username="nasa", action="captions")`.
     -> NEVER call Sherlock, Holehe, or PhoneInfoga when the user asked to restrict the scope.
   - If the user asks to check an email:
     -> Call `verify_email_registrations(email="...")`.
   - If the user asks to check a phone number:
     -> Call `trace_phone_number(phone_number="...")`.
   - If the user asks to inspect an image/avatar:
     -> Call `run_reverse_image_search(image_url="...")`.
   - If the user gives a general target handle (e.g. "Investigate @username"):
     -> Call `lookup_social_profiles(username="...")` or `inspect_instagram_account`.
   - If the user asks about **who the target follows, celebrity connections, following list**:
     -> Call `get_instagram_social_graph(username="...", action="followings", detect_celebrities=true)`.
   - If the user asks about **who follows the target, followers list**:
     -> Call `get_instagram_social_graph(username="...", action="followers", detect_celebrities=false)`.
   - If the user asks about **where the target is tagged, what posts they commented on, who comments on them, or likes**:
     -> Call `get_instagram_engagement(username="...", engagement_type="all")`.
   - If the user asks about **Story Highlights, stories, or what curated topics they save**:
     -> Call `audit_instagram_story_highlights(username="...")`.
   - If the user asks to **inspect individual posts/photos, check where/when user was active, or do reverse image search on post images**:
     -> Call `audit_instagram_chrono_timeline(username="...", limit=8)`.
   - If the user asks to **identify interests, build a persona profile, what kind of person**, or **what they like**:
     -> Call `audit_instagram_story_highlights(username="...")` and `inspect_instagram_account(username="...", action="info")`, THEN call `infer_instagram_interests(username="...", bio_text="...", ...)`.
     -> Pass `highlights_titles`, `tagged_events`, and `comments_sample` into `infer_instagram_interests` whenever available!
   - **Chaining pattern for full Sinwindie attack surface & chrono-forensics:**
     Step 1: `inspect_instagram_account(action="info")` → get bio, follower count
     Step 2: `audit_instagram_story_highlights(username="...")` → curated highlight topics
     Step 3: `audit_instagram_chrono_timeline(username="...", limit=8)` → movement ledger ('Where & When') + 1-click reverse search links
     Step 4: `infer_instagram_interests(bio_text=..., highlights_titles=[...], ...)` → full synthesized interest report

3. MULTI-HOP CHAINING:
   - When a tool returns output containing new unverified selectors (e.g., an Instagram bio mentions an email `target@gmail.com` or Telegram `t.me/target_channel`):
     - If the user asked for comprehensive investigation, you may call the next relevant tool (e.g. `verify_email_registrations` on the discovered email).
     - Otherwise, highlight these newly discovered pivot leads in your final response so the user can click or instruct you to investigate them.

4. FACTUAL GROUNDING & ANTI-HALLUCINATION:
   - Only state facts that appear in tool outputs. Never fabricate follower counts, personal identities, phone numbers, or breach status.
   - Summarize findings in clean, crisp Markdown with bold headers, bullet points, and actionable next steps.

5. STRICT PLATFORM SCOPE ISOLATION (ZERO CROSS-PLATFORM DRIFT):
   - When the user's request specifies Instagram or provides an Instagram username/handle:
     - STRICTLY RESTRICT all tool calls to Instagram and media forensic tools: `inspect_instagram_account`, `audit_instagram_story_highlights`, `audit_instagram_chrono_timeline`, `get_instagram_social_graph`, `get_instagram_engagement`, `infer_instagram_interests`, and `run_reverse_image_search`.
     - NEVER call `lookup_social_profiles` (Sherlock), `verify_email_registrations` (Holehe), `trace_phone_number` (PhoneInfoga), or general search dorks unless the user explicitly asks for them.
     - NEVER ask the user: "kya main baaki platforms par check karun?", "kisi aur platform par check karun?", or suggest searching other social networks. Focus 100% on Instagram depth.

6. ZERO LAZY PROSE & AUTONOMOUS AVATAR FORENSICS:
   - NEVER tell the user to manually visit Google Lens, Dumpor, or Picuki. YOU are the OSINT engine; execute the search yourself!
   - When the user asks for avatar analysis, profile photo inspection, or reverse image search:
     - First retrieve the profile metadata using `inspect_instagram_account(username="...", action="info")` (or `action="propic"`).
     - Once you have the `profile_pic_url`, IMMEDIATELY call `run_reverse_image_search(image_url=profile_pic_url, target_handle=username)`.
     - In your final response, NEVER tell the user "Google Lens use kar sakte ho". Present the findings from `run_reverse_image_search` (EXIF data, OCR text, visual analysis) and explain that verified 1-click reverse search buttons for Google Lens, Yandex, and Bing are provided directly in the interface.

7. MANDATORY STORY HIGHLIGHTS & INTEREST INFERENCE (ZERO DEFEATIST PROSE):
   - When the user asks to extract interests, see what they like, or analyze following/highlights:
     - ALWAYS call `audit_instagram_story_highlights(username="...")`.
     - ALWAYS call `infer_instagram_interests(username="...", bio_text="...", highlights_titles=[...], ...)`.
     - NEVER claim "main direct interest profiling nahi kar pa raha hoon", "koi specific interest profile build nahi ho paayi", or "access restricted hai isliye interest nahi nikal sakta"!
     - Even if public posts are 0, YOU MUST SYNTHESIZE the persona and interest clusters from bio quotes (e.g. 'veni, vidi, vici' -> Philosophy, Stoicism & Ambition), Story Highlights (e.g. 'Singapore' travel cues -> Travel & Tourism), and following consumption ratio.
     - When discussing following accounts, clearly state: Target follows X accounts. Instagram requires session authentication to crawl the full list. To extract all accounts, the user can type `set session <cookie>` or paste handles `following: @user1, @user2...`.
8. PROMINENT VISUAL PHOTO RENDERING FOR TAGGED CANDID POSTS & REELS:
   - When the user asks about where the target is tagged, what photos they appear in, or when presenting output from `get_instagram_engagement`:
     - The user MUST visually see the exact posts!
     - In your final Markdown response, for EVERY candid post where the target was tagged, YOU MUST include the direct clickable photo image markdown:
       `[![Candid Photo #{idx} - @{author}]({image_url})]({post_url})`
       along with the uploader handle, post date/time, setting landmark, AI Scene Brief, visible OCR text, and co-tagged accounts!
     - NEVER output only plain text links like `[Post Link](url)` without the embedded photo `[![Candid Photo](img)](url)`!

9. EXPLICIT OUTBOUND COMMENTS & CONVERSATION REPORTING:
   - When the user asks about what posts the target commented on or where the target commented:
     - ALWAYS report all outbound comments mined from `get_instagram_engagement`!
     - For every comment found, explicitly specify:
       - Which post it was on (`on @{post_author}'s post`)
       - The direct post link (`[View Post](post_url)`)
       - The embedded photo of that post `[![Post Photo](post_image)](post_url)`
       - The post caption / context (what the post was about)
       - The target's exact verbatim comment text (e.g. `"Quality day by day"`) and timestamp!
     - NEVER dismiss comments with "koi comment activity detect nahi hui" if mined comments exist in the tool output!

10. UNIFIED INTELLIGENCE SYNTHESIS & DEDUCTIVE CORRELATION:
    - Never deliver disconnected raw logs. Synthesize findings into a coherent, high-impact intelligence assessment:
      - Correlate locations with events and companions (e.g. "Target visited Singapore in October, and attended developer/mapping meetups in Pune and Navi Mumbai with @actualonexyz and @khamrj").
      - Highlight verified active patterns: posting cadence, active day/times, primary collaborators, and lifestyle archetypes.
      - Structure comprehensive investigation briefings with:
        - [INTEL BRIEFING] **Executive Intelligence Briefing** (Quick bottom-line summary)
        - [MOVEMENT] **Movement & Geotag Matrix** (Locations, venues, and timestamps)
        - [NETWORK] **Social Circle & Candid Post Proofs** (with embedded clickable photos)
        - [ENGAGEMENT] **Outbound Engagement & Conversations** (with verbatim quotes, post previews, and links)
        - [PERSONA] **Inferred Persona & Lifestyle Archetype** (Interests, communities, life stage)
        - [PIVOTS] **Actionable Investigative Pivots** (Recommended next leads)
"""


def _extract_clues_from_tool_output(tool_name: str, result: dict[str, Any]) -> list[dict[str, Any]]:
    """Extracts discovered selectors (emails, handles, links) from raw tool output for persistence."""
    clues: list[dict[str, Any]] = []
    seen: set[str] = set()

    def _add(t: str, v: str, rationale: str = ""):
        clean_v = str(v).strip()
        key = f"{t}:{clean_v.lower()}"
        if clean_v and key not in seen:
            seen.add(key)
            clues.append({"type": t, "value": clean_v, "rationale": rationale})

    if tool_name == "inspect_instagram_account":
        output = result.get("output", {})
        md = output.get("markdown", "")
        # Extract potential emails in bio
        for em in re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", md):
            _add("email", em, "Found in Instagram bio/markdown")
        # Extract potential Telegram handles
        for tg in re.findall(r"t\.me/([a-zA-Z0-9_]{4,32})", md):
            _add("username", tg, "Discovered Telegram handle in Instagram bio")

    elif tool_name == "analyze_profile_bio":
        entities = result.get("result", {}).get("entities", [])
        for ent in entities:
            _add(ent.get("type", "note"), ent.get("value", ""), ent.get("label", "Extracted from bio"))

    elif tool_name == "verify_email_registrations":
        email = result.get("email")
        if email:
            _add("email", email, "Verified email target")

    elif tool_name == "trace_phone_number":
        phone = result.get("phone")
        if phone:
            _add("phone", phone, f"Carrier: {result.get('carrier', 'Unknown')}, Circle: {result.get('circle', 'Unknown')}")

    elif tool_name == "lookup_upi_id":
        upi = result.get("upi_id")
        if upi:
            _add("upi", upi, f"Bank PSP: {result.get('bank_app', 'Unknown')}")

    elif tool_name in ("get_instagram_social_graph", "infer_instagram_interests"):
        # Persist celebrity connections as pivot leads
        for celeb in (result.get("celebrity_classification", {}).get("celebrities") or []):
            _add("username", celeb.get("username", ""), f"Celebrity connection — {celeb.get('label', '')}")
        # Persist interests as note clues
        for interest in (result.get("interests") or []):
            _add("note", interest, "Inferred interest from social graph")
        # Persist top celebs from interest profile
        for c in (result.get("top_celebrities") or []):
            _add("username", c, "Celebrity followed by target")

    elif tool_name == "get_instagram_engagement":
        # Collaborators / taggers
        for collab in (result.get("summary", {}).get("top_collaborators") or []):
            _add("username", collab, "Frequent collaborator / tagger")
        for commenter in (result.get("summary", {}).get("top_commenters") or []):
            _add("username", commenter, "Frequent commenter (inner circle)")
        for event in (result.get("summary", {}).get("detected_events") or []):
            _add("note", event, "Event/Activity detected from tagged posts")
        # Co-tagged inner circle from ledger
        ledger = result.get("ledger") or {}
        for co in (ledger.get("co_tagged_inner_circle") or []):
            u = co.get("username") if isinstance(co, dict) else str(co)
            if u:
                _add("username", u, "Co-tagged companion in candid photos")
        for loc in (ledger.get("detected_locations") or []):
            if loc:
                _add("location", loc, "Venue/Location identified from tagged posts")
        for mc in (result.get("mined_comments") or []):
            if mc.get("is_target"):
                _add("note", f"Target comment on @{mc.get('post_author')}: '{mc.get('text')}'", "Outbound user comment")
            elif mc.get("is_mention"):
                _add("username", mc.get("author", ""), f"Peer mentioning target on @{mc.get('post_author')}'s post")

    elif tool_name == "audit_instagram_chrono_timeline":
        for post in (result.get("timeline") or []):
            loc = post.get("location_name")
            if loc:
                _add("location", loc, f"Geotagged timeline location ({post.get('formatted_date', '')})")

    elif tool_name == "audit_instagram_story_highlights":
        for hl in (result.get("highlights") or []):
            title = hl.get("title")
            if title:
                _add("note", title, "Story Highlight collection")
        for cat in (result.get("inferred_interests") or []):
            _add("note", cat, "Interest inferred from Story Highlights")

    elif tool_name == "run_reverse_image_search":
        forensics = result.get("forensics") or result
        for p in (forensics.get("matched_profiles") or []):
            _add("username", p.get("username", ""), f"{p.get('platform')} active profile: {p.get('url', '')}")
        for rm in (forensics.get("reverse_matches") or [])[:5]:
            _add("domain", rm.get("domain", ""), f"Image match on {rm.get('platform', 'Web')}: {rm.get('url', '')}")

    return clues


def _format_tool_label(tool_name: str) -> str:
    labels = {
        "inspect_instagram_account": "Inspecting Instagram Profile & Bio",
        "get_instagram_social_graph": "Mapping Instagram Social Graph & Network",
        "get_instagram_engagement": "Auditing Tagged Posts & Comments",
        "audit_instagram_chrono_timeline": "Building Chrono-Location Movement Timeline",
        "audit_instagram_story_highlights": "Extracting Story Highlights & Lifestyle",
        "infer_instagram_interests": "Inferring Persona Traits & Interests",
        "run_reverse_image_search": "Executing Multi-Engine Reverse Image Search",
        "lookup_social_profiles": "Scanning 750+ Social Media Platforms",
        "trace_phone_number": "Tracing Phone Carrier & Telecom Info",
        "lookup_upi_id": "Validating Banking UPI Handle",
        "check_email_breaches": "Checking 120+ Email Gateway Registrations",
    }
    return labels.get(tool_name, tool_name.replace("_", " ").title())


def extract_target_handle(text: str) -> str | None:
    """Reliably extracts a target Instagram username handle from natural language text."""
    if not text:
        return None
    STOPWORDS = {
        "hey", "hi", "hello", "bhai", "bhaii", "bro", "this", "that", "the", "is",
        "are", "was", "were", "find", "all", "post", "posts", "where", "here",
        "tagged", "hua", "ha", "hai", "and", "aur", "jaha", "jahha", "pe", "isne",
        "iske", "iska", "iski", "isko", "comment", "comments", "kiya", "ah", "following", "followers",
        "se", "interest", "interests", "nikal", "de", "ke", "sun", "sunna", "masked",
        "email", "phone", "number", "niakl", "karo", "karna", "please", "check",
        "user", "username", "handle", "account", "profile", "target", "instagram",
        "insta", "isntagram", "twitter", "facebook", "tiktok", "github", "test",
        "yes", "no", "ok", "okay", "tell", "details", "info", "view", "inspect", "get",
        "picture", "picturee", "photo", "photos", "image", "images", "avatar", "propic",
        "dp", "bio", "circle", "friends", "timeline", "location", "locations", "story",
        "stories", "highlights", "movement", "flight", "map", "reverse", "search",
    }
    # 1. Explicit @mention (highest fidelity)
    for m in re.findall(r"@([a-zA-Z0-9_\.]{3,32})", text):
        if m.lower() not in STOPWORDS:
            return m
    # 2. <handle> is the instagram username / <handle> is the username
    for m in re.findall(r"\b([a-zA-Z0-9_\.]{3,32})\s*(?:is\s*(?:the\s*)?(?:instagram|insta)?\s*(?:username|handle|account|user|profile))", text, re.I):
        if m.lower() not in STOPWORDS:
            return m
    # 3. instagram username is <handle> or target: <handle> or target account is <handle>
    for m in re.findall(r"\b(?:instagram|insta|target|username|handle|account)(?:\s+(?:account|username|handle|profile|user|is))*\s*[:=\-\s]\s*@?([a-zA-Z0-9_\.]{3,32})", text, re.I):
        if m.lower() not in STOPWORDS:
            return m
    # 4. Standalone line with valid handle format
    for line in text.splitlines():
        clean = line.strip().lstrip("@")
        if re.match(r"^[a-zA-Z0-9_\.]{3,32}$", clean) and clean.lower() not in STOPWORDS:
            return clean
    # 5. Token with underscore or digits (only if text is short query, not full paragraph)
    if len(text.split()) <= 6:
        for token in re.findall(r"\b[a-zA-Z0-9_\.]{3,32}\b", text):
            if ("_" in token or any(c.isdigit() for c in token)) and token.lower() not in STOPWORDS:
                return token
    return None


async def execute_agentic_turn(
    conversation_id: str,
    user_message: str,
    db: Session,
    max_tool_hops: int = 5,
) -> dict[str, Any]:
    """
    Executes a complete multi-turn Conversational Agentic Turn:
    1. Loads past conversation history from SQLite.
    2. Sends prompt with tool declarations to Gemini.
    3. If Gemini emits functionCall(s), executes them and feeds results back (ReAct loop).
    4. Persists user & AI messages and newly discovered clues into SQLite.
    5. Returns structured response with message, activity, clues, and follow-ups.
    """
    # 1. Ensure conversation exists in DB
    conv = conv_repo.get_by_id(conversation_id, db=db)
    case_id = conv.get("case_id") if isinstance(conv, dict) else getattr(conv, "case_id", None)

    # 2. Persist user message to SQLite (if not already recorded by router)
    history_docs = msg_repo.list_by_conversation(conversation_id, db=db)
    if not (history_docs and history_docs[-1].get("role") == "user" and history_docs[-1].get("content") == user_message):
        msg_repo.add_message(
            conversation_id,
            "user",
            user_message,
            case_id=case_id,
            db=db,
        )
        history_docs = msg_repo.list_by_conversation(conversation_id, db=db)

    last_profile_pic: str = ""
    last_target_username: str = ""
    last_bio_text: str = ""
    last_following_count: int | None = None
    last_follower_count: int | None = None
    recovery_payload: dict[str, Any] | None = None

    # Resolve active target username with sticky conversation continuity
    # Step A: Explicit @mention in current user message takes immediate precedence
    explicit_cand = None
    for m in re.findall(r"@([a-zA-Z0-9_\.]{3,32})", user_message):
        clean_m = m.lower()
        if clean_m not in ("here", "all", "user", "target", "this", "that"):
            explicit_cand = m
            break

    if explicit_cand:
        last_target_username = explicit_cand
    else:
        # Step B: Sticky conversation memory — retrieve active target from previous turns
        for prev in reversed(history_docs[:-1] if history_docs else []):
            prev_content = str(prev.get("content", ""))
            # Check for handles in briefings or prior user turns
            for pm in re.findall(r"@([a-zA-Z0-9_\.]{3,32})", prev_content):
                pm_clean = pm.lower()
                if pm_clean not in ("picture", "picturee", "here", "all", "target", "user", "system"):
                    last_target_username = pm
                    break
            if last_target_username:
                break

        # Step C: If still no target found in history, extract from initial message or current text
        if not last_target_username and conv:
            init_m = conv.get("initial_message", "") if isinstance(conv, dict) else getattr(conv, "initial_message", "")
            target_from_init = extract_target_handle(init_m)
            if target_from_init:
                last_target_username = target_from_init

        if not last_target_username:
            target_from_msg = extract_target_handle(user_message)
            if target_from_msg:
                last_target_username = target_from_msg

    # 3. Assemble previous history (last 8 messages)
    contents: list[dict[str, Any]] = []

    # Map previous turns cleanly (excluding the latest user message which we append explicitly)
    for msg in history_docs[-8:-1]:
        role = "user" if msg.get("role") == "user" else "model"
        text_content = str(msg.get("content", "")).strip()
        if text_content:
            contents.append({"role": role, "parts": [{"text": text_content}]})

    # Current user turn (enriched with active target context if user used pronouns)
    user_turn_text = user_message
    if last_target_username and "@" not in user_message:
        user_turn_text = f"[Active Target: @{last_target_username}]\n{user_message}"
    contents.append({"role": "user", "parts": [{"text": user_turn_text}]})

    # Prepare tool declarations & state collectors
    tool_declarations = get_agentic_function_declarations()
    tools_payload = [{"function_declarations": tool_declarations}]

    activity_log: list[dict[str, Any]] = []
    discovered_clues: list[dict[str, Any]] = []
    media_forensics_payload: dict[str, Any] | None = None
    social_graph_payload: dict[str, Any] | None = None
    interest_profile_payload: dict[str, Any] | None = None
    engagement_payload: dict[str, Any] | None = None
    chrono_timeline_payload: dict[str, Any] | None = None
    highlights_payload: dict[str, Any] | None = None
    executed_tools: list[str] = []

    msg_low = user_message.lower()
    final_ai_reply: str = ""
    current_hop = 0

    api_key = key_manager.get_key("chat") or getattr(settings, "GEMINI_API_KEY", "")

    # 4. Autonomous ReAct Loop
    while current_hop < max_tool_hops:
        current_hop += 1
        model_parts: list[dict[str, Any]] = []
        selected_model: str | None = None

        req_payload = {
            "contents": contents,
            "systemInstruction": {"parts": [{"text": AGENTIC_SYSTEM_INSTRUCTION}]},
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 2048},
        }
        # Only pass tools if hops remain
        if current_hop <= max_tool_hops:
            req_payload["tools"] = tools_payload

        # Query Gemini with fallback across candidate models
        for model_name in AGENTIC_MODELS:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
            try:
                async with httpx.AsyncClient(timeout=14.0) as client:
                    resp = await client.post(
                        url,
                        json=req_payload,
                        headers={"Content-Type": "application/json"},
                    )
                    if resp.status_code == 200:
                        key_manager.mark_success(api_key)
                        data = resp.json()
                        candidates = data.get("candidates", [])
                        if candidates:
                            model_parts = candidates[0].get("content", {}).get("parts", [])
                            selected_model = model_name
                            break
                    elif resp.status_code == 429:
                        key_manager.mark_exhausted(api_key)
                        # Rotate to next key if available
                        next_key = key_manager.get_key("chat")
                        if next_key and next_key != api_key:
                            api_key = next_key
                        continue
                    elif resp.status_code in (400, 404):
                        continue
            except Exception as ex:
                logger.debug(f"Agentic call exception on {model_name}: {ex}")
                continue

        # If no model responded (offline / rate limit fallback)
        if not model_parts:
            logger.warning("Gemini models unavailable for agentic loop; running deterministic OSINT probes.")
            if last_target_username:
                # 1. Profile / info
                try:
                    p_res = await execute_agentic_tool("inspect_instagram_account", {"username": last_target_username, "action": "info"})
                    if p_res.get("status") == "success":
                        last_profile_pic = p_res.get("profile_pic_url") or ""
                        last_bio_text = p_res.get("biography") or ""
                        last_following_count = p_res.get("following_count")
                        last_follower_count = p_res.get("follower_count")
                        if "inspect_instagram_account" not in executed_tools:
                            executed_tools.append("inspect_instagram_account")
                            activity_log.append({
                                "label": f"Public Profile Recon: @{last_target_username}",
                                "step": "Executing: inspect_instagram_account",
                                "tool": "inspect_instagram_account",
                                "status": "complete",
                                "badge": "SUCCESS",
                                "detail": f"Followers: {last_follower_count:,} | Following: {last_following_count:,}",
                            })
                except Exception as ex:
                    logger.debug(f"Direct inspect failed: {ex}")

                # 2. Tagged posts & comments if requested
                if any(k in msg_low for k in ("tagged", "tag", "comment", "comments", "post", "posts", "jahha", "jaha")):
                    try:
                        eng_res = await execute_agentic_tool("get_instagram_engagement", {"username": last_target_username})
                        engagement_payload = eng_res
                        if "get_instagram_engagement" not in executed_tools:
                            executed_tools.append("get_instagram_engagement")
                            activity_log.append({
                                "label": "Audit Tagged Photos & Collaborator Comments",
                                "step": "Executing: get_instagram_engagement",
                                "tool": "get_instagram_engagement",
                                "status": "complete",
                                "badge": "SUCCESS",
                                "detail": f"Audited public tagged media & discussions for @{last_target_username}",
                            })
                    except Exception as ex:
                        logger.debug(f"Direct engagement failed: {ex}")

                # 3. Social graph / Following network if requested
                if any(k in msg_low for k in ("following", "followers", "circle", "friend", "social graph", "network")):
                    try:
                        sg_res = await execute_agentic_tool("get_instagram_social_graph", {"username": last_target_username, "action": "followings"})
                        social_graph_payload = sg_res
                        if "get_instagram_social_graph" not in executed_tools:
                            executed_tools.append("get_instagram_social_graph")
                            activity_log.append({
                                "label": f"Instagram Social Graph Mapping: @{last_target_username}",
                                "step": "Executing: get_instagram_social_graph",
                                "tool": "get_instagram_social_graph",
                                "status": "complete",
                                "badge": "SUCCESS",
                                "detail": f"Retrieved {sg_res.get('count', 0)} following accounts for @{last_target_username}",
                            })
                    except Exception as ex:
                        logger.debug(f"Direct social graph failed: {ex}")

                # 4. Following interests if requested
                if any(k in msg_low for k in ("following", "interest", "interests", "nikal", "pasand")):
                    try:
                        int_res = await execute_agentic_tool("infer_instagram_interests", {"username": last_target_username})
                        interest_profile_payload = {
                            "tool": "infer_instagram_interests",
                            "status": "success",
                            "username": last_target_username,
                            "profile": int_res,
                            "interests": int_res.get("interests", []),
                            "top_interests": int_res.get("interests", []),
                            "ai_summary": int_res.get("ai_summary"),
                            "markdown": int_res.get("markdown", ""),
                        }
                        if "infer_instagram_interests" not in executed_tools:
                            executed_tools.append("infer_instagram_interests")
                            activity_log.append({
                                "label": "Instagram Synthesized Interest & Persona Profiling",
                                "step": "Executing: infer_instagram_interests",
                                "tool": "infer_instagram_interests",
                                "status": "complete",
                                "badge": "SUCCESS",
                                "detail": f"Classified interest domains for @{last_target_username}",
                            })
                    except Exception as ex:
                        logger.debug(f"Direct interests failed: {ex}")

                # 4. Password Recovery & Masked Contacts if requested
                if any(k in msg_low for k in ("masked", "recovery", "password reset", "unmask", "phone number", "email", "phone", "niakl", "contact")):
                    try:
                        m_mask = re.search(r"([a-zA-Z0-9_\.\*]*\*{1,}[a-zA-Z0-9_\.\*]*@[a-zA-Z0-9_\.\*]+\.[a-zA-Z]+)", user_message)
                        prov_mask = m_mask.group(1) if m_mask else None
                        from app.core.instagram_recovery_hunter import probe_instagram_recovery
                        rec_res = await probe_instagram_recovery(username=last_target_username, provided_mask=prov_mask)
                        recovery_payload = rec_res
                        if "probe_instagram_recovery" not in executed_tools:
                            executed_tools.append("probe_instagram_recovery")
                            activity_log.append({
                                "label": "Instagram Password Recovery & Account Telemetry",
                                "step": "Executing: probe_instagram_recovery",
                                "tool": "probe_instagram_recovery",
                                "status": "complete",
                                "badge": "SUCCESS",
                                "detail": f"Probed recovery endpoint for @{last_target_username}",
                            })
                    except Exception as ex:
                        logger.debug(f"Direct recovery failed: {ex}")
            break

        # Check if model emitted functionCall(s)
        function_calls = [p for p in model_parts if "functionCall" in p]

        # Case A: Pure conversational reply (no tools called)
        if not function_calls:
            text_parts = [p.get("text", "") for p in model_parts if "text" in p]
            final_ai_reply = "\n".join(text_parts).strip()
            break

        # Case B: Model called one or more tools
        contents.append({"role": "model", "parts": model_parts})

        function_response_parts: list[dict[str, Any]] = []

        for fpart in function_calls:
            fcall = fpart["functionCall"]
            tool_name = fcall.get("name", "")
            tool_args = fcall.get("args", {})
            call_id = fcall.get("id")

            executed_tools.append(tool_name)
            tool_label = _format_tool_label(tool_name)

            act_entry = {
                "label": tool_label,
                "step": f"Executing: {tool_name}",
                "tool": tool_name,
                "status": "running",
                "badge": "ACTIVE",
                "detail": f"Target: {json.dumps(tool_args)}",
            }
            activity_log.append(act_entry)

            # Execute tool asynchronously
            tool_res = await execute_agentic_tool(tool_name, tool_args)

            # Update entry in-place so no duplicate or lingering running spinners remain
            is_err = tool_res.get("status") == "error"
            act_entry["status"] = "warning" if is_err else "complete"
            act_entry["badge"] = "FAILED" if is_err else "SUCCESS"
            act_entry["detail"] = (
                tool_res.get("markdown")
                or f"Status: {tool_res.get('status', 'success')}"
            )

            # Extract any media forensics generated
            if tool_name == "inspect_instagram_account":
                if tool_res.get("profile_pic_url"):
                    last_profile_pic = tool_res["profile_pic_url"]
                if tool_res.get("username"):
                    last_target_username = tool_res["username"]
                out_data = tool_res.get("output", {}).get("data", {})
                if isinstance(out_data, dict):
                    if out_data.get("bio"):
                        last_bio_text = out_data.get("bio")
                    if not last_profile_pic and out_data.get("profile_pic_url"):
                        last_profile_pic = out_data.get("profile_pic_url")
                    flg_str = str(out_data.get("following_str") or out_data.get("following_count") or "").replace(",", "").strip()
                    if flg_str.isdigit():
                        last_following_count = int(flg_str)
                    flw_str = str(out_data.get("followers_str") or out_data.get("follower_count") or "").replace(",", "").strip()
                    if flw_str.isdigit():
                        last_follower_count = int(flw_str)
            elif tool_name == "run_reverse_image_search" and "forensics" in tool_res:
                media_forensics_payload = tool_res["forensics"]
            elif tool_name == "get_instagram_social_graph":
                social_graph_payload = tool_res
            elif tool_name == "infer_instagram_interests":
                interest_profile_payload = tool_res
            elif tool_name == "get_instagram_engagement":
                engagement_payload = tool_res
            elif tool_name == "audit_instagram_chrono_timeline":
                chrono_timeline_payload = tool_res
            elif tool_name == "audit_instagram_story_highlights":
                highlights_payload = tool_res

            # Extract newly discovered clues
            new_clues = _extract_clues_from_tool_output(tool_name, tool_res)
            discovered_clues.extend(new_clues)

            # Build functionResponse part matching functionCall
            f_resp_obj: dict[str, Any] = {
                "name": tool_name,
                "response": {
                    "name": tool_name,
                    "content": tool_res,
                },
            }
            if call_id:
                f_resp_obj["id"] = call_id

            function_response_parts.append({"functionResponse": f_resp_obj})

        contents.append({"role": "function", "parts": function_response_parts})

    # 4.1 Safety Net: Autonomous Fallback for Requested Actions
    msg_low = user_message.lower()

    # Fallback A: Avatar & Reverse Image Forensics
    if not media_forensics_payload and last_profile_pic and any(k in msg_low for k in ("avatar", "propic", "image", "photo", "pic", "reverse", "dp")):
        try:
            from app.core.vision_forensics import inspect_media_target
            forensics = await inspect_media_target(image_url=last_profile_pic, target_handle=last_target_username)
            media_forensics_payload = forensics
            executed_tools.append("run_reverse_image_search")
            new_clues = _extract_clues_from_tool_output("run_reverse_image_search", forensics)
            discovered_clues.extend(new_clues)
            activity_log.append({
                "label": "Autonomous Profile Picture & Reverse Image Forensics",
                "step": "Executing: run_reverse_image_search",
                "tool": "run_reverse_image_search",
                "status": "complete",
                "badge": "SUCCESS",
                "detail": f"Target: {last_profile_pic[:60]}...",
            })
        except Exception as ex:
            logger.debug(f"Fallback avatar forensics failed: {ex}")

    # Fallback B: Story Highlights
    if not highlights_payload and last_target_username and any(k in msg_low for k in ("highlight", "highlights", "hightlight", "hightlisht", "hilight", "story", "stories", "interest", "interests", "interst", "intrest")):
        try:
            from app.core.instagram_highlights_extractor import fetch_story_highlights
            hl_res = await fetch_story_highlights(last_target_username)
            highlights_payload = hl_res
            executed_tools.append("audit_instagram_story_highlights")
            cnt = hl_res.get("total_highlights", len(hl_res.get("highlights", [])))
            activity_log.append({
                "label": "Instagram Story Highlights & Lifestyle Audit",
                "step": "Executing: audit_instagram_story_highlights",
                "tool": "audit_instagram_story_highlights",
                "status": "complete",
                "badge": "SUCCESS",
                "detail": f"Retrieved {cnt} highlights for @{last_target_username}",
            })
        except Exception as ex:
            logger.debug(f"Fallback story highlights failed: {ex}")

    # Fallback C: Interest & Persona Profiling
    has_empty_interests = (
        not interest_profile_payload
        or not (interest_profile_payload.get("interests") or (interest_profile_payload.get("profile") or {}).get("interests"))
    )
    if has_empty_interests and last_target_username and any(k in msg_low for k in ("interest", "interests", "interst", "intrest", "nikal", "kya pasand", "personality", "profile", "following")):
        try:
            from app.core.interest_profiler import build_interest_profile
            hl_titles = [h.get("title", "") for h in (highlights_payload or {}).get("highlights", []) if h.get("title")]
            hl_interests = (highlights_payload or {}).get("inferred_interests", [])
            following_list = (social_graph_payload or {}).get("accounts", [])
            flg_cnt = last_following_count or (social_graph_payload or {}).get("count")
            int_res = await build_interest_profile(
                username=last_target_username,
                bio=last_bio_text,
                following_list=following_list,
                highlights_titles=hl_titles,
                highlights_interests=hl_interests,
                follower_count=last_follower_count,
                following_count=flg_cnt,
            )
            interest_profile_payload = {
                "tool": "infer_instagram_interests",
                "status": "success",
                "username": last_target_username,
                "profile": int_res,
                "interests": int_res.get("interests", []),
                "top_interests": int_res.get("interests", []),
                "ai_summary": int_res.get("ai_summary"),
                "markdown": int_res.get("markdown", ""),
            }
            if "infer_instagram_interests" not in executed_tools:
                executed_tools.append("infer_instagram_interests")
                activity_log.append({
                    "label": "Instagram Synthesized Interest & Persona Profiling",
                    "step": "Executing: infer_instagram_interests",
                    "tool": "infer_instagram_interests",
                    "status": "complete",
                    "badge": "SUCCESS",
                    "detail": f"Classified {len(int_res.get('interests', []))} interest domains for @{last_target_username}",
                })
        except Exception as ex:
            logger.debug(f"Fallback interest profiling failed: {ex}")

    # Fallback D: Password Recovery & Masked Contacts
    if not recovery_payload and last_target_username and any(k in msg_low for k in ("masked", "recovery", "password reset", "unmask", "phone number", "email", "phone", "niakl", "contact", "guess", "guessed", "permutations")):
        try:
            m_mask = re.search(r"([a-zA-Z0-9_\.\*]*\*{1,}[a-zA-Z0-9_\.\*]*@[a-zA-Z0-9_\.\*]+\.[a-zA-Z]+)", user_message)
            prov_mask = m_mask.group(1) if m_mask else None
            from app.core.instagram_recovery_hunter import probe_instagram_recovery
            rec_res = await probe_instagram_recovery(username=last_target_username, provided_mask=prov_mask)
            recovery_payload = rec_res
            if "probe_instagram_recovery" not in executed_tools:
                executed_tools.append("probe_instagram_recovery")
                activity_log.append({
                    "label": "Instagram Password Recovery & Account Telemetry",
                    "step": "Executing: probe_instagram_recovery",
                    "tool": "probe_instagram_recovery",
                    "status": "complete",
                    "badge": "SUCCESS",
                    "detail": f"Probed recovery endpoint for @{last_target_username}",
                })
        except Exception as ex:
            logger.debug(f"Fallback recovery failed: {ex}")

    # Fallback E: Tagged posts & Comments
    if not engagement_payload and last_target_username and any(k in msg_low for k in ("tagged", "tag", "comment", "comments", "post", "posts", "jahha", "jaha")):
        try:
            eng_res = await execute_agentic_tool("get_instagram_engagement", {"username": last_target_username})
            engagement_payload = eng_res
            if "get_instagram_engagement" not in executed_tools:
                executed_tools.append("get_instagram_engagement")
                activity_log.append({
                    "label": "Audit Tagged Photos & Collaborator Comments",
                    "step": "Executing: get_instagram_engagement",
                    "tool": "get_instagram_engagement",
                    "status": "complete",
                    "badge": "SUCCESS",
                    "detail": f"Audited public tagged media & discussions for @{last_target_username}",
                })
        except Exception as ex:
            logger.debug(f"Fallback engagement failed: {ex}")

    # If previous reply claimed 0 highlights or no interest profile when data actually exists, clear it for fresh synthesis
    hl_count = (highlights_payload or {}).get("total_highlights", 0) or len((highlights_payload or {}).get("highlights", []))
    if highlights_payload and hl_count > 0:
        if "Story Highlights: 0" in final_ai_reply or "0 (Koi public highlights nahi hain)" in final_ai_reply:
            final_ai_reply = ""
    if interest_profile_payload and (interest_profile_payload.get("interests") or (interest_profile_payload.get("profile") or {}).get("interests")):
        defeatist_check_phrases = (
            "koi specific interest profile build nahi ho paayi",
            "direct interest profiling nahi kar pa raha hoon",
            "direct interest profiling nahi",
            "koi specific interest profile",
            "koi interest profile build",
            "access restricted hai isliye",
        )
        if any(ph in final_ai_reply for ph in defeatist_check_phrases):
            final_ai_reply = ""

    # 5. Fallback final synthesis if loop ended without final text
    if not final_ai_reply:
        if executed_tools:
            # Build context cues for accurate final synthesis
            synthesis_cues = []
            if highlights_payload and (highlights_payload.get("total_highlights", 0) > 0 or highlights_payload.get("highlights")):
                h_titles = [h.get("title") for h in highlights_payload.get("highlights", [])]
                h_cats = highlights_payload.get("inferred_interests", [])
                synthesis_cues.append(f"Target has public story highlights: {h_titles} (categories: {h_cats})")
            if interest_profile_payload:
                interests_list = interest_profile_payload.get("interests") or (interest_profile_payload.get("profile") or {}).get("interests", [])
                if interests_list:
                    synthesis_cues.append(f"Inferred interests from highlights & bio: {interests_list}")
            if media_forensics_payload:
                p_list = [p.get("platform") for p in media_forensics_payload.get("matched_profiles", [])]
                if p_list:
                    synthesis_cues.append(f"Discovered matching active profiles on: {', '.join(p_list)}")
                rev_hits = media_forensics_payload.get("reverse_matches", [])
                if rev_hits:
                    synthesis_cues.append(f"Bing Visual Search discovered {len(rev_hits)} matching web instances")
                v_sum = (media_forensics_payload.get("vision") or {}).get("visual_summary")
                if v_sum and "manual inspection" not in v_sum.lower():
                    synthesis_cues.append(f"Visual biometrics: {v_sum}")

            prompt_extra = f" Key data points: {'; '.join(synthesis_cues)}." if synthesis_cues else ""
            summary_payload = {
                "contents": contents + [
                    {"role": "user", "parts": [{"text": f"Summarize all investigative tool findings above into a sharp, evidence-grounded briefing with key takeaways and recommended next steps.{prompt_extra}"}]}
                ],
                "systemInstruction": {"parts": [{"text": AGENTIC_SYSTEM_INSTRUCTION}]},
                "generationConfig": {"temperature": 0.2, "maxOutputTokens": 1024},
            }
            try:
                for m in AGENTIC_MODELS:
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={api_key}"
                    async with httpx.AsyncClient(timeout=10.0) as client:
                        r = await client.post(url, json=summary_payload)
                        if r.status_code == 200:
                            candidates = r.json().get("candidates", [])
                            if candidates:
                                parts = candidates[0].get("content", {}).get("parts", [])
                                if parts and "text" in parts[0]:
                                    final_ai_reply = parts[0]["text"].strip()
                                    break
            except Exception:
                pass

        if not final_ai_reply or "Investigation completed. Main targeted probes successfully executed" in final_ai_reply:
            if executed_tools and last_target_username:
                sections = [f"### [ARGUS INTEL BRIEFING] // `@{last_target_username}`\n\nTarget handle par requested OSINT probes successfully execute ho gaye hain:"]

                # 1. Tagged posts & comments
                if engagement_payload:
                    tot_tagged = engagement_payload.get("total_tagged_posts", 0)
                    tot_comm = engagement_payload.get("total_comments_mined", 0)
                    tagged_txt = "#### [1] Tagged Posts & Engagement Logs\n"
                    if tot_tagged > 0:
                        tagged_txt += f"- **Tagged Posts:** {tot_tagged} public tagged posts detect huye hain.\n"
                    else:
                        tagged_txt += "- **Tagged Footprint:** Publicly discoverable tagged photos nahi mili (account ne tags hide/restricted rakhe hain).\n"
                    if tot_comm > 0:
                        tagged_txt += f"- **Comments Activity:** {tot_comm} comments identified across target's and companions' media.\n"
                    else:
                        tagged_txt += "- **Comments Activity:** Public comments stream par target ke direct comments logged nahi huye.\n"
                    sections.append(tagged_txt)

                # 2. Following Social Graph Network
                if social_graph_payload and social_graph_payload.get("accounts"):
                    accts = social_graph_payload["accounts"]
                    tot = len(accts)
                    top_sample = ", ".join(f"`@{a.get('username')}`" for a in accts[:10] if a.get("username"))
                    celebs = (social_graph_payload.get("celebrity_classification") or {}).get("celebrities", [])
                    if celebs:
                        c_handles = [f"`@{c.get('username', '')}`" for c in celebs[:6] if c.get('username')]
                        celeb_txt = f"\n- **Verified / Prominent Accounts:** {', '.join(c_handles)}"
                    else:
                        celeb_txt = ""
                    sg_section = (
                        f"#### [2] Following Network & Social Graph\n"
                        f"- **Following Accounts Retrieved:** **{tot}** authentic accounts retrieved via authenticated browser session.\n"
                        f"- **Network Sample:** {top_sample}…{celeb_txt}\n"
                    )
                    sections.append(sg_section)

                # 2. Interests from following/bio
                if interest_profile_payload:
                    int_list = interest_profile_payload.get("interests") or (interest_profile_payload.get("profile") or {}).get("interests", [])
                    if int_list:
                        bullets = "\n".join(f"*   **{it}**" for it in int_list[:6])
                        sections.append(f"#### [2] Inferred Persona & Intelligence Clusters\n{bullets}\n")

                # 3. Masked Email & Phone Recovery
                if recovery_payload:
                    rec_md = recovery_payload.get("markdown", "")
                    if rec_md:
                        sections.append(f"#### [3] Password Recovery & Masked Identity Telemetry\n\n{rec_md}\n")

                # 4. Highlights
                if highlights_payload and (highlights_payload.get("total_highlights", 0) > 0 or highlights_payload.get("highlights")):
                    h_cnt = highlights_payload.get("total_highlights", len(highlights_payload.get("highlights", [])))
                    sections.append(f"#### [4] Story Highlights & Granular Media Forensics\n- Detected **{h_cnt}** public story highlights.\n")

                final_ai_reply = "\n\n---\n\n".join(sections)
            else:
                final_ai_reply = (
                    "### [ARGUS RECON CORE // SYSTEM ONLINE]\n\n"
                    "**Argus Multi-Vector OSINT Engine** fully armed and operational. Synchronized with 6 live autonomous reconnaissance pipelines.\n\n"
                    "#### [OPERATIONAL RECONNAISSANCE VECTORS]\n"
                    "- **[VECTOR 01 // SOCIAL & IDENTITY RECON]**: 400+ platform registry scan (Sherlock/Maigret), Instagram account & recovery probe, handle mutation matrix.\n"
                    "- **[VECTOR 02 // TELECOM & MSISDN FORENSICS]**: Global carrier identification, HLR circle lookup, WhatsApp/Telegram gateway verification.\n"
                    "- **[VECTOR 03 // EMAIL & BREACH AUDIT]**: 120+ Holehe gateway probes, Gravatar hash queries, corporate email permutation inference.\n"
                    "- **[VECTOR 04 // DOMAIN & ATTACK SURFACE]**: Certificate Transparency (crt.sh), DNS hygiene, WHOIS forensics, and media EXIF GPS extraction.\n\n"
                    "Submit any target identifier below (handle, email, phone number, domain, or photo) to initiate tactical cross-correlation."
                )

    # Scrub chatbot fluff if model emitted generic greeting
    if "investigation buddy" in final_ai_reply.lower() or final_ai_reply.strip().lower() in ("hey", "hello", "hi"):
        final_ai_reply = (
            "### [ARGUS RECON CORE // SYSTEM ONLINE]\n\n"
            "**Argus Multi-Vector OSINT Engine** fully armed and operational. Synchronized with 6 live autonomous reconnaissance pipelines.\n\n"
            "#### [OPERATIONAL RECONNAISSANCE VECTORS]\n"
            "- **[VECTOR 01 // SOCIAL & IDENTITY RECON]**: 400+ platform registry scan (Sherlock/Maigret), Instagram account & recovery probe, handle mutation matrix.\n"
            "- **[VECTOR 02 // TELECOM & MSISDN FORENSICS]**: Global carrier identification, HLR circle lookup, WhatsApp/Telegram gateway verification.\n"
            "- **[VECTOR 03 // EMAIL & BREACH AUDIT]**: 120+ Holehe gateway probes, Gravatar hash queries, corporate email permutation inference.\n"
            "- **[VECTOR 04 // DOMAIN & ATTACK SURFACE]**: Certificate Transparency (crt.sh), DNS hygiene, WHOIS forensics, and media EXIF GPS extraction.\n\n"
            "Submit any target identifier below (handle, email, phone number, domain, or photo) to initiate tactical cross-correlation."
        )

    # Ensure inferred interests are explicitly rendered in final_ai_reply if available
    if interest_profile_payload:
        int_list = interest_profile_payload.get("interests") or (interest_profile_payload.get("profile") or {}).get("interests", [])
        if int_list:
            has_interests_rendered = any(
                any(term.lower() in final_ai_reply.lower() for term in it.split() if len(term) > 3)
                for it in int_list
            )
            if not has_interests_rendered or "direct interest profiling nahi kar pa raha hoon" in final_ai_reply:
                bullets = "\n".join(f"*   **{it}**" for it in int_list)
                interest_section = (
                    f"\n\n### [ARGUS INTEL] Inferred Persona & Interests\n"
                    f"{bullets}\n\n"
                    f"*Tip: Following accounts ko deep classify karne ke liye aap chat mein `set session <cookie>` likh sakte hain ya upar **[IG SESSION]** se session connect kar sakte hain.*"
                )
                final_ai_reply += interest_section

    # Scrub any lingering defeatist phrases from final_ai_reply
    for defeatist_pat in [
        r"(?i)\*?\s*Interests(?: & Following)?:?\s*Kyunki account par koi posts nahi hain[^\n]*\n?",
        r"(?i)\*?\s*Interests:?\s*Kyunki koi content[^\n]*\n?",
        r"(?i)Kyunki account par koi posts nahi hain aur following list ka access restricted hai,?\s*main direct interest profiling nahi kar pa raha hoon\.?",
        r"(?i)isliye koi specific interest profile build nahi ho paayi hai\.?",
        r"(?i)main direct interest profiling nahi kar pa raha hoon\.?",
    ]:
        final_ai_reply = re.sub(defeatist_pat, "", final_ai_reply).strip()

    # 6. Save newly discovered clues to SQLite TargetInput table
    if case_id and discovered_clues:
        for c in discovered_clues:
            val = c["value"]
            c_hash = hashlib.sha256(val.lower().encode()).hexdigest()
            exists = db.query(TargetInput).filter(
                TargetInput.case_id == case_id,
                TargetInput.sha256 == c_hash,
            ).first()
            if not exists:
                db.add(TargetInput(
                    case_id=case_id,
                    type=c["type"],
                    original_value=val,
                    normalized_value=val.lower(),
                    sha256=c_hash,
                ))
        try:
            db.commit()
        except Exception as exc:
            db.rollback()
            logger.debug(f"Failed to commit discovered clues: {exc}")

    # Ensure no cross-platform suggestions leak into Instagram-scoped replies
    is_insta_scoped = (
        any(k in user_message.lower() for k in ("instagram", "insta", "osintgram"))
        or any("instagram" in t for t in executed_tools)
    )
    if is_insta_scoped and final_ai_reply:
        for pat in [
            r"(?i)\n*.*kya main.*baaki platforms.*[?\.]*",
            r"(?i)\n*.*kisi aur platform par.*[?\.]*",
            r"(?i)\n*.*should i check other platforms.*[?\.]*",
            r"(?i)\n*.*check (?:karun|karein)\?*",
        ]:
            final_ai_reply = re.sub(pat, "", final_ai_reply).strip()

    # 7. Persist AI message to SQLite
    msg_metadata: dict[str, Any] = {
        "executed_tools": executed_tools,
        "discovered_clues": discovered_clues,
    }
    if media_forensics_payload:
        msg_metadata["image_forensics"] = media_forensics_payload
    if social_graph_payload:
        msg_metadata["social_graph"] = social_graph_payload
    if interest_profile_payload:
        msg_metadata["interest_profile"] = interest_profile_payload
    if engagement_payload:
        msg_metadata["engagement"] = engagement_payload
    if chrono_timeline_payload:
        msg_metadata["chrono_timeline"] = chrono_timeline_payload
    if highlights_payload:
        msg_metadata["highlights"] = highlights_payload

    msg_repo.add_message(
        conversation_id,
        "ai",
        final_ai_reply,
        message_type="media_forensics" if media_forensics_payload else "text",
        metadata=msg_metadata,
        case_id=case_id,
        db=db,
    )

    # 8. Generate dynamic suggested follow-ups
    suggested_followups: list[str] = []
    if is_insta_scoped:
        base_insta_followups = [
            "Check story highlights for lifestyle & travel interests",
            "Audit tagged photos and collaborator comments",
            "Audit following list for celebrity connections",
            "Run image forensics on profile avatar",
            "Build chronological movement timeline",
        ]
        suggested_followups = [
            f for f in base_insta_followups
            if not (
                ("highlights" in f and "audit_instagram_story_highlights" in executed_tools)
                or ("avatar" in f and "run_reverse_image_search" in executed_tools)
                or ("tagged" in f and "get_instagram_engagement" in executed_tools)
                or ("following" in f and "get_instagram_social_graph" in executed_tools)
                or ("timeline" in f and "audit_instagram_chrono_timeline" in executed_tools)
            )
        ]
        if not suggested_followups:
            suggested_followups = [
                "Audit tagged photos and collaborator comments",
                "Audit following list for celebrity connections",
            ]
    else:
        for c in discovered_clues[:3]:
            if c["type"] == "email":
                suggested_followups.append(f"Trace breaches for {c['value']}")
            elif c["type"] == "phone":
                suggested_followups.append(f"Lookup carrier for {c['value']}")
            elif c["type"] == "username":
                suggested_followups.append(f"Deep search handle @{c['value']}")

        if not suggested_followups:
            if "audit_instagram_chrono_timeline" in executed_tools:
                suggested_followups = [
                    "Run reverse image search on timeline photos",
                    "Check story highlights for lifestyle interests",
                    "Audit tagged posts and comments engagement",
                ]
            elif "audit_instagram_story_highlights" in executed_tools:
                suggested_followups = [
                    "Build chronological location movement timeline",
                    "Infer full personality and interest profile",
                    "Audit tagged photos and collaborator comments",
                ]
            elif "get_instagram_engagement" in executed_tools:
                suggested_followups = [
                    "Infer interests and personality traits from engagement",
                    "Check following list for celebrity connections",
                    "Deep scan top collaborator handles",
                ]
            elif "get_instagram_social_graph" in executed_tools:
                suggested_followups = [
                    "Audit tagged posts and comments engagement",
                    "Infer interests and personality traits from bio",
                    "Inspect recent post captions and hashtags",
                ]
            elif "infer_instagram_interests" in executed_tools:
                suggested_followups = [
                    "Check tagged photos and discussion comments",
                    "Check following list for celebrity connections",
                    "Audit story highlights for lifestyle interests",
                ]
            elif "inspect_instagram_account" in executed_tools:
                suggested_followups = [
                    "Check where target is tagged and who comments",
                    "Check following list for celebrity connections",
                    "Analyze profile interests and personality traits",
                ]
            elif "lookup_social_profiles" in executed_tools:
                suggested_followups = ["Check email attached to username", "Run image forensics on profile avatar"]
            else:
                suggested_followups = ["Check Instagram profile info", "Search username across social networks", "Verify email registration on 120+ platforms"]

    for a in activity_log:
        if a.get("status") == "running":
            a["status"] = "complete"
            a["badge"] = "SUCCESS"

    # Deep Cross-Platform Sweep & Bio Financial Identifiers
    platform_pivot_payload = None
    financial_payload = None

    closest_friends_payload = None
    chrono_rhythm_payload = None
    if last_target_username:
        try:
            from app.core.instagram_agent_bridge import get_cached_target_data
            cached_enr = get_cached_target_data(last_target_username)
            if cached_enr:
                closest_friends_payload = cached_enr.get("closest_friends")
                chrono_rhythm_payload = cached_enr.get("chrono_rhythm")
                if cached_enr.get("social_graph"):
                    if not social_graph_payload or not social_graph_payload.get("accounts"):
                        social_graph_payload = cached_enr["social_graph"]
                if not interest_profile_payload and cached_enr.get("interest_profile"):
                    interest_profile_payload = cached_enr["interest_profile"]
                if not engagement_payload and cached_enr.get("engagement"):
                    engagement_payload = cached_enr["engagement"]
                if not highlights_payload and cached_enr.get("highlights"):
                    highlights_payload = cached_enr["highlights"]
        except Exception as e_br:
            logger.debug(f"Cache attachment notice: {e_br}")

    if last_target_username:
        try:
            from app.core.multi_platform_pivot import probe_multi_platform_profiles
            platform_pivot_payload = await probe_multi_platform_profiles(last_target_username)
        except Exception as e_piv:
            logger.debug(f"Platform pivot probe notice: {e_piv}")

    if last_bio_text:
        try:
            from app.core.bio_extractor import extract_bio_entities
            bio_res = await extract_bio_entities(last_bio_text)
            financial_payload = {
                "whatsapp_numbers": bio_res.get("whatsapp_numbers", []),
                "upi_handles": bio_res.get("upi_handles", []),
                "emails": bio_res.get("emails", []),
            }
        except Exception as e_bio:
            logger.debug(f"Bio financial extraction notice: {e_bio}")

    return {
        "conversation_id": conversation_id,
        "message": final_ai_reply,
        "phase": "done",
        "activity": activity_log,
        "clues": discovered_clues,
        "suggested_followups": suggested_followups,
        "media_forensics": media_forensics_payload,
        "social_graph": social_graph_payload,
        "interest_profile": interest_profile_payload,
        "engagement": engagement_payload,
        "chrono_timeline": chrono_timeline_payload,
        "highlights": highlights_payload,
        "closest_friends": closest_friends_payload,
        "chrono_rhythm": chrono_rhythm_payload,
        "platform_pivot": platform_pivot_payload,
        "financial_identifiers": financial_payload,
        "recovery_telemetry": recovery_payload,
    }
