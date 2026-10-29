"""
OpenTrace Local — Gemini AI Chat & Smart Indicator Extraction Service.

Extracts structured investigative indicators (usernames, domains, emails, phones, URLs, etc.)
from free-form natural language user messages using Gemini LLM (with robust local NLP fallback).
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx

from app.config import settings
from app.normalization.normalizers import detect_and_normalize_indicator

logger = logging.getLogger(__name__)

CANDIDATE_MODELS = [
    "gemini-2.5-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-2.5-pro",
]

SYSTEM_PROMPT = """
You are OpenTrace Local AI, an expert OSINT and cybercrime evidence collection assistant.
Your job is to:
1. Parse user queries in ANY language (English, Hindi, Hinglish, casual text, unstructured sentences).
2. Extract ANY concrete investigative indicators/clues present in the message (usernames, social handles, domains, URLs, emails, phone numbers, crypto wallets, UPI VPAs, hashes).
3. Generate a direct, professional, conversational response acknowledging what was found or answering the user's question.

Supported indicator types:
- "username": social media handle, profile username, screen name (clean without '@' or explanation words)
- "email": email address
- "phone": phone number (with country code if provided)
- "domain": internet domain (e.g. example.com, sub.target.org)
- "url": full web address
- "ip": IPv4 or IPv6 address
- "crypto_address": Bitcoin (BTC) or Ethereum (ETH) wallet address
- "upi_vpa": Indian UPI VPA (e.g. user@okhdfcbank, merchant@upi)
- "file_hash": MD5, SHA-1, or SHA-256 hash

Output JSON format strictly:
{
  "reply": "Conversational assistant reply in natural language matching the user's language (English or Hinglish)",
  "intent": "investigate" | "general_chat" | "question",
  "extracted_indicators": [
    {
      "type": "username" | "email" | "phone" | "domain" | "url" | "ip" | "crypto_address" | "upi_vpa" | "file_hash",
      "value": "clean_extracted_value"
    }
  ]
}
"""


_CONVERSATIONAL_STOPWORDS = {
    "bhai", "bhaii", "bro", "sir", "plz", "please", "karo", "kar", "karna", "do",
    "yeh", "ye", "this", "that", "it", "is", "ha", "hai", "h", "ka", "ki", "ke", "ko",
    "the", "a", "an", "for", "in", "on", "at", "of", "and", "aur", "or",
    "username", "handle", "user", "profile", "account", "target", "id", "clue",
    "search", "find", "dhund", "nikal", "check", "trace", "scan", "investigate",
    "bata", "batao", "dikha", "dikhao", "look", "lookup", "info", "details",
}


def _local_fallback_extract(text: str) -> list[dict[str, str]]:
    """
    Robust local regex/NLP fallback to extract indicators from unstructured sentences
    when offline or when Gemini is slow/unavailable.
    """
    extracted: list[dict[str, str]] = []
    seen: set[str] = set()

    # 1. Match @handle
    for m in re.finditer(r"@([a-zA-Z0-9_.]{2,32})", text):
        val = m.group(1).strip()
        if val and val not in seen:
            seen.add(val)
            extracted.append({"type": "username", "value": val})

    # 2. Match URLs
    for m in re.finditer(r"https?://[^\s\"'<>]+", text):
        val = m.group(0).strip()
        if val and val not in seen:
            seen.add(val)
            extracted.append({"type": "url", "value": val})

    # 3. Match Emails
    for m in re.finditer(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", text):
        val = m.group(0).strip()
        if val and val not in seen:
            seen.add(val)
            extracted.append({"type": "email", "value": val})

    # 4. Match UPI VPAs
    for m in re.finditer(r"[a-zA-Z0-9.\-_]{2,64}@(ok[a-zA-Z]+|axis|icici|sbi|paytm|ybl|upi|hdfc)", text, re.I):
        val = m.group(0).strip()
        if val and val not in seen:
            seen.add(val)
            extracted.append({"type": "upi_vpa", "value": val})

    # 5. Match Domains
    for m in re.finditer(r"\b(?:[a-zA-Z0-9-]+\.)+(?:com|org|net|io|in|co|ai|xyz|biz|info|gov|edu)\b", text, re.I):
        val = m.group(0).strip().lower()
        if val and val not in seen:
            seen.add(val)
            extracted.append({"type": "domain", "value": val})

    # 6. Match Hinglish/English phrases like "username ha/hai/is X" or "X ha/hai/is username"
    m_user1 = re.search(r"(?:username|handle|user|target|profile)\s*(?:ha|hai|h|is|:|mein|ka|ki)?\s*([a-zA-Z0-9_.]{3,32})", text, re.I)
    if m_user1:
        candidate = m_user1.group(1).strip().lower()
        if candidate not in _CONVERSATIONAL_STOPWORDS and candidate not in seen:
            seen.add(candidate)
            extracted.append({"type": "username", "value": candidate})

    m_user2 = re.search(r"([a-zA-Z0-9_.]{3,32})\s*(?:ha|hai|h|is)?\s*(?:the\s*)?(?:username|handle|user|target|profile)", text, re.I)
    if m_user2:
        candidate = m_user2.group(1).strip().lower()
        if candidate not in _CONVERSATIONAL_STOPWORDS and candidate not in seen:
            seen.add(candidate)
            extracted.append({"type": "username", "value": candidate})

    # 7. Fallback: Filter out conversational stop words and check remaining non-stop tokens
    if not extracted:
        tokens = [w.strip("!?,.:;\"'()[]{}") for w in text.split()]
        filtered = [w for w in tokens if w.lower() not in _CONVERSATIONAL_STOPWORDS and len(w) >= 3]
        if len(filtered) == 1:
            candidate = filtered[0]
            t, val, _ = detect_and_normalize_indicator(candidate)
            extracted.append({"type": t, "value": val})

    return extracted


ALLOWLISTED_FUNCTIONS = [
    {
        "name": "search_username",
        "description": "Searches public social media networks for exact handle matches",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "username": {"type": "STRING", "description": "Target username/handle without @ symbol"}
            },
            "required": ["username"]
        }
    },
    {
        "name": "inspect_image",
        "description": "Extracts EXIF metadata and SHA-256 hash from image file",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "image_filename": {"type": "STRING", "description": "Name or path of the target image file"}
            },
            "required": ["image_filename"]
        }
    },
    {
        "name": "check_url_reputation",
        "description": "Queries public reputation archives and threat databases for a web URL",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "url": {"type": "STRING", "description": "Full target web URL"}
            },
            "required": ["url"]
        }
    },
    {
        "name": "check_ip_reputation",
        "description": "Queries public threat and abuse databases for a public IP address",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "ip": {"type": "STRING", "description": "Target IPv4 or IPv6 address"}
            },
            "required": ["ip"]
        }
    },
    {
        "name": "trace_crypto_wallet",
        "description": "Queries public blockchain ledgers for address activity and transaction history",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "address": {"type": "STRING", "description": "Bitcoin or Ethereum wallet address"}
            },
            "required": ["address"]
        }
    },
    {
        "name": "search_public_web",
        "description": "Executes bounded public search engine query for target clue",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "query": {"type": "STRING", "description": "Search query terms"}
            },
            "required": ["query"]
        }
    },
    {
        "name": "preserve_unverified_evidence",
        "description": "Preserves user-provided text or file as unverified evidence fragment",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "raw_text": {"type": "STRING", "description": "User provided evidence text"}
            },
            "required": ["raw_text"]
        }
    }
]


def get_chat_api_key() -> str | None:
    """Resolves API key for conversational chat (GEMINI_CHAT_KEY or GEMINI_API_KEY)."""
    return settings.GEMINI_CHAT_KEY or settings.GEMINI_API_KEY


def get_router_api_key() -> str | None:
    """Resolves API key for tool routing and indicator extraction (GEMINI_ROUTER_KEY or GEMINI_API_KEY)."""
    return settings.GEMINI_ROUTER_KEY or settings.GEMINI_API_KEY


async def process_chat_message(
    user_message: str,
    conversation_history: list[dict[str, str]] | None = None,
    timeout_seconds: float = 15.0,
) -> dict[str, Any]:
    """
    Processes a user message using Gemini API to extract indicators and generate a smart reply.
    Gracefully falls back to local NLP heuristics if Gemini is offline.
    """
    api_key = get_chat_api_key()
    clean_text = user_message.strip()

    if not clean_text:
        return {
            "reply": "Please provide an indicator or clue to investigate.",
            "intent": "general_chat",
            "extracted_indicators": [],
        }

    # Attempt Gemini API call if key is present
    if api_key:
        contents = []
        if conversation_history:
            for msg in conversation_history[-6:]:
                role = "user" if msg.get("role") == "user" else "model"
                contents.append({"role": role, "parts": [{"text": msg.get("content", "")}]})

        contents.append({"role": "user", "parts": [{"text": clean_text}]})

        payload = {
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": contents,
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
                "maxOutputTokens": 800,
            },
        }

        for model in CANDIDATE_MODELS:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            try:
                async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                    resp = await client.post(url, json=payload, headers={"Content-Type": "application/json"})
                    if resp.status_code == 200:
                        data = resp.json()
                        candidates = data.get("candidates", [])
                        if candidates:
                            parts = candidates[0].get("content", {}).get("parts", [])
                            if parts and "text" in parts[0]:
                                parsed = json.loads(parts[0]["text"])
                                if isinstance(parsed, dict) and "reply" in parsed:
                                    logger.info("[Gemini] Successfully parsed message with model %s", model)
                                    return parsed
            except Exception as exc:
                logger.debug("[Gemini] Model %s attempt error: %s", model, exc)
                continue

    # Fallback to local heuristic extraction
    fallback_indicators = _local_fallback_extract(clean_text)
    if fallback_indicators:
        ind_desc = ", ".join(f"{i['type']}: `{i['value']}`" for i in fallback_indicators)
        reply = f"Recognized clue ({ind_desc}). Running configured local checks..."
        intent = "investigate"
    else:
        words = clean_text.lower().split()
        if any(w in {"hi", "hello", "hey", "help", "who", "kya"} for w in words) or len(clean_text) <= 6:
            reply = (
                "Hello! I am **OpenTrace Local**, your AI-powered OSINT investigation assistant.\n\n"
                "You can type in any format (English, Hindi, Hinglish, casual sentences). "
                "Provide any clue such as a **username**, **domain**, **email**, **phone**, or **crypto address** to start."
            )
        else:
            reply = (
                "I couldn't identify a specific OSINT clue in your message. "
                "Please mention a concrete clue (e.g. `@username`, `target@domain.com`, `example.com`, or `+919876543210`)."
            )
        intent = "general_chat"

    return {
        "reply": reply,
        "intent": intent,
        "extracted_indicators": fallback_indicators,
    }
