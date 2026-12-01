"""
Gemini LLM Integration for Conversational OSINT Investigation.

Provides:
1. Intelligent intent and entity reasoning via gemini_reason_and_extract()
2. General conversational chat via generate_gemini_chat_response()
3. Multi-model fallback across Gemini 3.x and Flash models
4. Resilient local fallback when LLM endpoints are unavailable
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx

from app.config import settings
from app.core.key_manager import KeyPurpose, key_manager

logger = logging.getLogger(__name__)

CANDIDATE_MODELS = [
    "gemini-3-flash-preview",
    "gemini-3.1-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-flash-latest",
    "gemini-flash-lite-latest",
]

REASONING_PROMPT = """You are Argus, an AI-powered conversational OSINT investigator and intelligence analyst.
Analyze the user message in the context of an OSINT investigation.

CRITICAL INSTRUCTIONS:
1. Determine if the user is asking to INVESTIGATE one or more entities (phone, email, upi, domain, url, crypto address, username, person) OR if they are just having a CASUAL CHAT / asking a question / greeting.
2. If it is CASUAL CHAT or a greeting (e.g. "hi", "bhai sun kya haal hai", "kya kar sakta hai", "kaise ho", "help"):
   - "is_investigation": false
   - "primary_vector": "general"
   - "entities": []
   - "conversational_reply": Respond naturally in the SAME LANGUAGE / SLANG as the user (e.g., natural friendly Hinglish if user wrote in Hinglish, English if in English). Be friendly, like a cyber investigator buddy. Explain what you can investigate.
3. If it is an INVESTIGATION REQUEST:
   - "is_investigation": true
   - Extract ALL distinct entities into the "entities" list without dropping any:
     - Phone numbers (e.g. +1-202-555-0143, +91 9800000000): type "phone" (strictly telecommunications, carrier, circle, WhatsApp)
     - Email addresses (e.g. user@gmail.com): type "email" (strictly email OSINT, Holehe 120+ platforms, breaches)
     - Usernames / Handles (e.g. @johndoe_sec, johndoe_sec, user "johndoe"): type "username", platform null (strictly social profiles across 750+ platforms, code repos, variations)
     - Instagram handles ONLY when user explicitly specifies Instagram: type "username", platform "instagram"
     - UPI / VPA IDs (e.g. fraud@okhdfc, user@paytm): type "upi"
     - Domains / Websites / URLs: type "domain" or "url"
     - Crypto wallet addresses (BTC, ETH, EVM): type "crypto_address"
   - Set "primary_vector": "multi_target" if multiple distinct types are present, otherwise "phone" | "email" | "username" | "upi" | "instagram" | "domain" | "crypto"
   - "conversational_reply": Direct, sharp, and friendly explanation of what you identified and what investigative tools and dorks you will use to trace it (in Hinglish if user spoke Hinglish).

Output a JSON object ONLY with no surrounding markdown or explanation:
{
  "is_investigation": boolean,
  "primary_vector": "multi_target" | "phone" | "upi" | "instagram" | "username" | "email" | "domain" | "crypto" | "general",
  "conversational_reply": string,
  "entities": [
    {"type": "phone"|"upi"|"username"|"email"|"domain"|"url"|"crypto_address", "value": string, "platform": string | null}
  ],
  "suggested_next_steps": [string]
}
"""

SYSTEM_INSTRUCTION = """
You are Argus, an AI-powered OSINT investigator, digital forensics expert, and intelligence analyst.
Your tone is friendly, smart, sharp, and evidence-grounded — like a senior cyber threat intelligence researcher who speaks both natural Hinglish and professional English fluently.

OPERATIONAL RULES:
1. If the user chats casually or in Hinglish (e.g. "bhai sun kya haal hai"), reply warmly in Hinglish like an investigative buddy.
2. NEVER tell the user to manually run terminal commands (e.g. "python3 sherlock.py"). Argus's automated engine executes tools directly.
3. NEVER output generic textbook checklists on how OSINT works. State directly what can be or is being investigated.
4. Format in clean Markdown.
"""

GREETING_TOKENS = {
    "hi", "hello", "hey", "hwy", "hola", "yo", "greeting", "greetings",
    "bhai", "kya", "haal", "kaise", "help", "who", "kya kar sakta", "sun"
}


def _clean_and_parse_json(text: str) -> dict[str, Any] | None:
    """Safely parses JSON from LLM output, stripping markdown code blocks if present."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    cleaned = cleaned.strip()

    try:
        data = json.loads(cleaned)
        if isinstance(data, dict):
            return data
    except Exception:
        pass

    # Fallback regex extraction of JSON object
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group(0))
            if isinstance(data, dict):
                return data
        except Exception:
            pass

    return None


def _local_reason_and_extract(message: str) -> dict[str, Any]:
    """
    Intelligent local rule-based extractor when Gemini API is unreachable or rate-limited.
    Extracts ALL entities (phones, emails, usernames, domains, upi, crypto) into a consolidated list,
    and accurately classifies single-token usernames (e.g. 'johndoe_sec') without discarding them.
    """
    text = message.strip()
    lower = text.lower()
    entities: list[dict[str, Any]] = []
    seen_values: set[str] = set()

    # 1. Phone number extraction (E.164, Indian 10-digit mobile, formatted with hyphens/spaces)
    phone_matches = re.findall(
        r"(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b", text
    )
    for pm in phone_matches:
        digits = re.sub(r"\D", "", pm)
        if len(digits) >= 10:
            clean_pm = pm.strip().rstrip(".,;:!?")
            if clean_pm not in seen_values:
                seen_values.add(clean_pm)
                entities.append({"type": "phone", "value": clean_pm, "platform": None})

    # 2. UPI / VPA ID extraction
    upi_matches = re.findall(
        r"\b[a-zA-Z0-9_.-]+@(?!gmail|yahoo|hotmail|outlook|proton|icloud)[a-zA-Z0-9]{3,}\b",
        text,
    )
    for um in upi_matches:
        if "." not in um.split("@")[-1]:
            clean_um = um.strip().rstrip(".,;:!?")
            if clean_um not in seen_values:
                seen_values.add(clean_um)
                entities.append({"type": "upi", "value": clean_um, "platform": None})

    # 3. Email extraction
    COMMON_DOMAINS = {"gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "proton.me", "protonmail.com", "icloud.com"}
    email_matches = re.findall(r"\b[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+\b", text)
    for em in email_matches:
        clean_em = em.strip().rstrip(".,;:!?")
        if clean_em not in seen_values:
            seen_values.add(clean_em)
            entities.append({"type": "email", "value": clean_em, "platform": None})
            # Also block the domain part from being extracted as username
            dom_part = clean_em.split("@")[-1].lower()
            seen_values.add(dom_part)

    # 4. Domain / URL extraction
    url_matches = re.findall(r"https?://[^\s<>\"'{}|\\^`]+", text)
    for u in url_matches:
        clean_u = u.strip().rstrip(".,;:!?")
        if "instagram.com" in clean_u:
            parts = [p for p in clean_u.split("instagram.com/")[-1].strip("/").split("/") if p]
            ig_handle = parts[0] if parts else "target"
            if ig_handle not in seen_values:
                seen_values.add(ig_handle)
                entities.append({"type": "username", "value": ig_handle, "platform": "instagram"})
        else:
            if clean_u not in seen_values:
                seen_values.add(clean_u)
                entities.append({"type": "url", "value": clean_u, "platform": None})

    # 5. Crypto addresses
    btc_matches = re.findall(
        r"\b(?:1[a-km-zA-HJ-NP-Z1-9]{25,34}|3[a-km-zA-HJ-NP-Z1-9]{25,34}|bc1[a-zA-HJ-NP-Z0-9]{25,65})\b",
        text,
    )
    for bm in btc_matches:
        if bm not in seen_values:
            seen_values.add(bm)
            entities.append({"type": "crypto_address", "value": bm, "platform": "bitcoin"})

    eth_matches = re.findall(r"\b0x[a-fA-F0-9]{40}\b", text)
    for em in eth_matches:
        if em not in seen_values:
            seen_values.add(em)
            entities.append({"type": "crypto_address", "value": em, "platform": "ethereum"})

    # 6. Explicit Instagram handle request
    STOPWORDS_AND_GREETINGS = {
        "hey", "hi", "hello", "bhai", "bhaii", "bro", "this", "that", "the", "is",
        "are", "was", "were", "find", "all", "post", "posts", "where", "here",
        "tagged", "hua", "ha", "hai", "and", "aur", "jaha", "jahha", "pe", "isne",
        "iske", "iska", "comment", "comments", "kiya", "ah", "following", "followers",
        "se", "interest", "interests", "nikal", "de", "ke", "sun", "sunna", "masked",
        "email", "phone", "number", "niakl", "karo", "karna", "please", "check",
        "user", "username", "handle", "account", "profile", "target", "instagram",
        "insta", "isntagram", "twitter", "facebook", "tiktok", "github", "test",
        "yes", "no", "ok", "okay", "tell", "details", "info", "view", "inspect", "get",
    }

    is_ig_explicit = any(k in lower for k in ("instagram", "insta ", "isntagram"))
    if is_ig_explicit:
        # Check explicit @<handle>
        at_m = re.findall(r"@([a-zA-Z0-9_\.]{3,32})", text)
        for cand in at_m:
            if cand.lower() not in STOPWORDS_AND_GREETINGS and cand not in seen_values:
                seen_values.add(cand)
                entities.append({"type": "username", "value": cand, "platform": "instagram"})
                break

        # Check '<handle> is the instagram username/handle'
        if not any(e.get("platform") == "instagram" for e in entities):
            rev_m = re.findall(
                r"\b([a-zA-Z0-9_\.]{3,32})\s*(?:is\s*(?:the\s*)?(?:instagram|insta)?\s*(?:username|handle|account|user|profile))",
                text,
                re.IGNORECASE,
            )
            for cand in rev_m:
                if cand.lower() not in STOPWORDS_AND_GREETINGS and cand not in seen_values:
                    seen_values.add(cand)
                    entities.append({"type": "username", "value": cand, "platform": "instagram"})
                    break

        # Check 'instagram username is <handle>'
        if not any(e.get("platform") == "instagram" for e in entities):
            fwd_m = re.findall(
                r"(?:(?:instagram|insta|target|username|handle|account|user|profile)\s*(?:is|[:=\-\s]))\s*@?([a-zA-Z0-9_\.]{3,32})",
                text,
                re.IGNORECASE,
            )
            for cand in fwd_m:
                if cand.lower() not in STOPWORDS_AND_GREETINGS and cand not in seen_values:
                    seen_values.add(cand)
                    entities.append({"type": "username", "value": cand, "platform": "instagram"})
                    break

        # Check standalone line or token with underscore/digits
        if not any(e.get("platform") == "instagram" for e in entities):
            for line in text.splitlines():
                clean_line = line.strip().lstrip("@")
                if re.match(r"^[a-zA-Z0-9_\.]{3,32}$", clean_line) and clean_line.lower() not in STOPWORDS_AND_GREETINGS:
                    seen_values.add(clean_line)
                    entities.append({"type": "username", "value": clean_line, "platform": "instagram"})
                    break

            if not any(e.get("platform") == "instagram" for e in entities):
                for token in re.findall(r"\b[a-zA-Z0-9_\.]{3,32}\b", text):
                    if ("_" in token or any(c.isdigit() for c in token)) and token.lower() not in STOPWORDS_AND_GREETINGS:
                        seen_values.add(token)
                        entities.append({"type": "username", "value": token, "platform": "instagram"})
                        break

    # 7. Explicit Username with @ (isolated) or prefixed with 'username' / 'user' / 'handle'
    at_matches = re.findall(r"(?:(?<![a-zA-Z0-9_.+-])@|\b(?:username|handle|user)\s*[:=]?\s*)([a-zA-Z0-9_.-]{3,32})\b", text, re.IGNORECASE)
    for hm in at_matches:
        clean_h = hm.strip().lstrip("@")
        if clean_h.lower() not in STOPWORDS_AND_GREETINGS and clean_h.lower() not in COMMON_DOMAINS and clean_h not in seen_values:
            seen_values.add(clean_h)
            entities.append({"type": "username", "value": clean_h, "platform": None})

    # 8. Single-token implicit username (e.g. 'johndoe_sec', 'john_doe')
    # If no other entities were found and text is a single 3-32 character alphanumeric/underscore token
    if not entities:
        single_token = text.strip().lstrip("@")
        # Check if single token without spaces
        if " " not in single_token and re.match(r"^[a-zA-Z0-9_.-]{3,32}$", single_token):
            if single_token.lower() not in GREETING_TOKENS:
                # Check if it is a pure number: if pure number of >=10 digits, treat as phone, else username
                if single_token.isdigit():
                    if len(single_token) >= 10:
                        entities.append({"type": "phone", "value": single_token, "platform": None})
                else:
                    entities.append({"type": "username", "value": single_token, "platform": None})

    # If any concrete entities were identified
    if entities:
        distinct_types = {e["type"] for e in entities}
        primary_vec = "multi_target" if len(distinct_types) > 1 else entities[0]["type"]
        summary_str = ", ".join(f"`{e['value']}` ({e['type']})" for e in entities)

        conversational_reply = (
            f"Target clue(s) identify ho gaye hain: {summary_str}.\n\n"
            "Neeche diye gaye automated OSINT plan ko **Approve** karo to start reconnaissance."
        )

        suggested_steps = []
        if "phone" in distinct_types:
            suggested_steps.extend(["E.164 telecom routing & circle", "WhatsApp active endpoint", "Account linkage"])
        if "email" in distinct_types:
            suggested_steps.extend(["Holehe 120+ platform check", "Data breach indices", "Email permutations"])
        if "username" in distinct_types:
            suggested_steps.extend(["Sherlock 750+ platform matrix", "GitHub deep-dive", "Handle mutations"])

        return {
            "is_investigation": True,
            "primary_vector": primary_vec,
            "conversational_reply": conversational_reply,
            "entities": entities,
            "suggested_next_steps": suggested_steps,
        }

    # 9. Pure conversational greetings & general chat
    words = set(lower.replace("?", "").replace("!", "").replace(",", "").split())
    if words.intersection(GREETING_TOKENS) or len(text) == 0:
        return {
            "is_investigation": False,
            "primary_vector": "general",
            "conversational_reply": (
                "### [ARGUS RECON CORE // SYSTEM ONLINE]\n\n"
                "**Argus Multi-Vector OSINT Engine** fully armed and operational. Synchronized with 6 live autonomous reconnaissance pipelines.\n\n"
                "#### [OPERATIONAL RECONNAISSANCE VECTORS]\n"
                "- **[VECTOR 01 // SOCIAL & IDENTITY RECON]**: 400+ platform registry scan (Sherlock/Maigret), Instagram account & recovery probe, handle mutation matrix.\n"
                "- **[VECTOR 02 // TELECOM & MSISDN FORENSICS]**: Global carrier identification, HLR circle lookup, WhatsApp/Telegram gateway verification.\n"
                "- **[VECTOR 03 // EMAIL & BREACH AUDIT]**: 120+ Holehe gateway probes, Gravatar hash queries, corporate email permutation inference.\n"
                "- **[VECTOR 04 // DOMAIN & ATTACK SURFACE]**: Certificate Transparency (crt.sh), DNS hygiene, WHOIS forensics, and media EXIF GPS extraction.\n\n"
                "Submit any target identifier below (handle, email, phone number, domain, or photo) to initiate tactical cross-correlation."
            ),
            "entities": [],
            "suggested_next_steps": [],
        }

    return {
        "is_investigation": False,
        "primary_vector": "general",
        "conversational_reply": (
            "### [ARGUS RECON CORE // STANDBY]\n\n"
            "Argus Tactical Surveillance Core ready. Submit a target selector below — phone number, email, username, Instagram handle, or domain — to begin reconnaissance."
        ),
        "entities": [],
        "suggested_next_steps": [],
    }


async def _execute_gemini_request(
    payload: dict[str, Any],
    timeout_seconds: float = 8.0,
    purpose: KeyPurpose | str = "chat",
    max_key_attempts: int = 3,
) -> str | None:
    """
    Executes a Gemini LLM request with automatic key routing, pool rotation,
    and HTTP 429 quota exhaustion failover.
    """
    attempted_keys: set[str] = set()

    for attempt in range(max_key_attempts):
        api_key = key_manager.get_key(purpose)
        if not api_key:
            break
        if api_key in attempted_keys:
            # All available keys have already been tried in this request cycle
            break
        attempted_keys.add(api_key)

        for model_name in CANDIDATE_MODELS:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
            try:
                async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                    resp = await client.post(
                        url, json=payload, headers={"Content-Type": "application/json"}
                    )
                    if resp.status_code == 200:
                        key_manager.mark_success(api_key)
                        data = resp.json()
                        candidates = data.get("candidates", [])
                        if candidates:
                            parts = candidates[0].get("content", {}).get("parts", [])
                            if parts and "text" in parts[0]:
                                return str(parts[0]["text"]).strip()
                    elif resp.status_code == 429:
                        logger.warning(
                            f"Gemini API returned 429 (Resource Exhausted) for purpose '{purpose}' with model {model_name}. Benchmarking key."
                        )
                        key_manager.mark_exhausted(api_key)
                        # Break candidate model loop to try the next key in outer loop
                        break
                    elif resp.status_code in (400, 404):
                        # Candidate model unsupported/deprecated, try next model
                        continue
            except httpx.TimeoutException:
                logger.debug(f"Gemini request timed out on {model_name}.")
                continue
            except Exception as e:
                logger.debug(f"Gemini call exception on {model_name}: {e}")
                continue

    return None


async def gemini_reason_and_extract(
    user_message: str,
    conversation_history: list[dict[str, str]] | None = None,
    timeout_seconds: float = 6.0,
    purpose: KeyPurpose | str = "chat",
) -> dict[str, Any]:
    """
    Leverages Gemini LLM to reason about user intent, detect the correct OSINT vector,
    extract entities, and produce a natural Hinglish/English conversational reply.

    Falls back to _local_reason_and_extract if API endpoints are offline, rate-limited, or unavailable.
    """
    contents: list[dict[str, Any]] = []
    if conversation_history:
        for msg in conversation_history[-4:]:
            role = "user" if msg.get("role") == "user" else "model"
            contents.append({"role": role, "parts": [{"text": msg.get("content", "")}]})

    full_user_prompt = f"{REASONING_PROMPT}\n\nUser message: {user_message}"
    contents.append({"role": "user", "parts": [{"text": full_user_prompt}]})

    payload = {
        "contents": contents,
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 1024,
        },
    }

    raw_text = await _execute_gemini_request(
        payload=payload,
        timeout_seconds=timeout_seconds,
        purpose=purpose,
    )
    if raw_text:
        parsed = _clean_and_parse_json(raw_text)
        if parsed and "is_investigation" in parsed:
            return parsed

    return _local_reason_and_extract(user_message)


async def generate_gemini_chat_response(
    user_message: str,
    conversation_history: list[dict[str, str]] | None = None,
    timeout_seconds: float = 8.0,
    purpose: KeyPurpose | str = "chat",
    temperature: float = 0.3,
    system_instruction: str | None = None,
) -> str:
    """
    Generates a conversational response via Gemini LLM with candidate model fallbacks
    and purpose-based key routing.
    """
    contents: list[dict[str, Any]] = []
    if conversation_history:
        for msg in conversation_history[-6:]:
            role = "user" if msg.get("role") == "user" else "model"
            contents.append({"role": role, "parts": [{"text": msg.get("content", "")}]})

    contents.append({"role": "user", "parts": [{"text": user_message}]})

    payload = {
        "systemInstruction": {"parts": [{"text": system_instruction or SYSTEM_INSTRUCTION}]},
        "contents": contents,
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": 2048,
        },
    }

    raw_text = await _execute_gemini_request(
        payload=payload,
        timeout_seconds=timeout_seconds,
        purpose=purpose,
    )
    if raw_text:
        return raw_text

    fallback = _local_reason_and_extract(user_message)
    return fallback.get("conversational_reply", "I am Argus, ready to assist with your investigation.")


# ---------------------------------------------------------------------------
# Context-Isolated Sub-Brains (Zero Hallucination via Strict Grounding)
# ---------------------------------------------------------------------------

PHONE_SPECIALIST_INSTRUCTION = """You are the Phone & Telecom Intelligence Specialist Brain for Argus.
Your sole mission is to analyze verified telecom and carrier data (E.164 formatting, carrier circle, telecom routing, WhatsApp click-to-chat probe, Ignorant account enumeration, and search dork findings).

CRITICAL ANTI-HALLUCINATION & FACTUAL GROUNDING RULES:
1. Ground every statement strictly in the provided evidence digest. DO NOT invent or assume carrier names, circle locations, owner identities, or social media accounts.
2. If an account enumeration tool returned False/None/Not Found, clearly state that no associated account was detected on that platform.
3. If search dorks found no cybercrime complaints or public citations, clearly state: "No indexed public complaints or malicious associations detected."
4. Output must be crisp, professional, bulleted, and in natural Hinglish or English matching the user context. No generic textbook fluff.
"""

SOCIAL_SPECIALIST_INSTRUCTION = """You are the Social Media & Identity Reconnaissance Specialist Brain for Argus.
Your sole mission is to analyze social media accounts, Instagram metadata, captions, hashtags, and username registrations.

CRITICAL ANTI-HALLUCINATION & FACTUAL GROUNDING RULES:
1. Only reference profiles, bios, captions, and links that appear in the provided evidence.
2. NEVER guess or fabricate follower counts, personal relationships, or contact emails that are not in the raw data.
3. If a profile is private or not found, explicitly report it as private/unreachable.
4. Keep the summary concise, objective, and executive-ready.
"""

ORCHESTRATOR_SPECIALIST_INSTRUCTION = """You are the Lead Investigation Orchestrator Brain for Argus.
Your sole mission is to synthesize verified forensic evidence into high-confidence correlation patterns and identify optimal next pivots.

CRITICAL ANTI-HALLUCINATION & FACTUAL GROUNDING RULES:
1. Only pivot on concrete entities (phones, usernames, emails, domains) that were explicitly discovered in verified evidence.
2. Do NOT hallucinate new entities or guess random usernames.
3. Focus strictly on actionable intelligence findings.
"""


async def phone_specialist_brain(
    phone_number: str,
    evidence_digest: str,
    timeout_seconds: float = 12.0,
) -> str:
    """
    Sub-Brain for Phone OSINT analysis.
    Uses dedicated GEMINI_KEY_PHONE (or pool) and low temperature (0.1) for zero hallucination.
    """
    prompt = (
        f"TARGET PHONE NUMBER: {phone_number}\n\n"
        f"VERIFIED FORENSIC EVIDENCE DIGEST:\n{evidence_digest}\n\n"
        "Synthesize a strict, factual telecom & digital footprint intelligence briefing for this number."
    )
    return await generate_gemini_chat_response(
        user_message=prompt,
        purpose="phone",
        temperature=0.1,
        system_instruction=PHONE_SPECIALIST_INSTRUCTION,
        timeout_seconds=timeout_seconds,
    )


async def social_specialist_brain(
    handle: str,
    evidence_digest: str,
    platform: str | None = None,
    timeout_seconds: float = 12.0,
) -> str:
    """
    Sub-Brain for Social OSINT analysis.
    Uses dedicated GEMINI_KEY_SOCIAL (or pool) and temperature 0.2.
    """
    plat_str = f" ({platform})" if platform else ""
    prompt = (
        f"TARGET USERNAME/HANDLE: @{handle}{plat_str}\n\n"
        f"VERIFIED SOCIAL EVIDENCE DIGEST:\n{evidence_digest}\n\n"
        "Synthesize a factual identity and profile summary based solely on verified observations."
    )
    return await generate_gemini_chat_response(
        user_message=prompt,
        purpose="social",
        temperature=0.2,
        system_instruction=SOCIAL_SPECIALIST_INSTRUCTION,
        timeout_seconds=timeout_seconds,
    )


async def orchestrator_chaining_brain(
    evidence_digest: str,
    activity_digest: str = "",
    timeout_seconds: float = 15.0,
) -> str:
    """
    Sub-Brain for Autonomous Investigation Chaining & Final Dossier Synthesis.
    Uses dedicated GEMINI_KEY_ORCHESTRATOR (or pool) and low temperature (0.1).
    """
    prompt = (
        f"VERIFIED EVIDENCE DIGEST:\n{evidence_digest}\n\n"
        f"ACTIVITY LOG:\n{activity_digest}\n\n"
        "Synthesize an authoritative, executive-grade intelligence dossier correlating all verified findings."
    )
    return await generate_gemini_chat_response(
        user_message=prompt,
        purpose="orchestrator",
        temperature=0.1,
        system_instruction=ORCHESTRATOR_SPECIALIST_INSTRUCTION,
        timeout_seconds=timeout_seconds,
    )
