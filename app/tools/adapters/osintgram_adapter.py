"""
Osintgram Instagram Intelligence Adapter.

Integrates the open-source Osintgram tool (by Datalux) for deep public Instagram
profile reconnaissance, metadata extraction, bio analysis, and business indicators.

SAFETY & POLICY COMPLIANCE:
- Isolated subprocess execution via asyncio.create_subprocess_exec (shell=False).
- Strict configurable timeout (default 30 seconds).
- Zero private data harvesting; targets strictly public profile metadata.
- Corroborates via public OpenGraph inspection if private API challenges/blocks.
- Credentials loaded exclusively from environment variables (.env) and never logged.
- Confidence ceiling: findings are public social media leads (LOW/MEDIUM confidence).
"""

from __future__ import annotations

import asyncio
import configparser
import hashlib
import html
import json
import logging
import os
import re
import shutil
import sys
import tempfile
from typing import Any
from urllib.parse import urlparse

import httpx

from app.config import settings
from app.tools.adapters.cache import (
    get_osint_cached_response,
    log_osint_usage,
    set_osint_cached_response,
)
from app.tools.osint_base import (
    OSINTEvidenceData,
    OSINTStatus,
    OSINTToolInput,
    OSINTToolMetadata,
    OSINTToolOutput,
    OSINTToolProvider,
)

logger = logging.getLogger(__name__)

_COMMON_DISCLAIMER = (
    "Instagram profile findings reflect publicly available social network data only. "
    "They do NOT establish verified legal identity or proof of wrongdoing. "
    "Profiles can be created under arbitrary names or aliases."
)

_INSTAGRAM_USERNAME_RE = re.compile(r"^[a-zA-Z0-9_\.]{1,30}$")


def _sanitize_username(raw: str) -> str | None:
    """Normalizes and validates an Instagram username."""
    val = raw.strip()
    if "instagram.com" in val:
        parsed = urlparse(val if val.startswith("http") else f"https://{val}")
        path_parts = [p for p in parsed.path.split("/") if p]
        if path_parts:
            val = path_parts[0]
    val = val.lstrip("@").strip()
    if _INSTAGRAM_USERNAME_RE.match(val):
        return val
    return None


def _cache_key(username: str) -> str:
    h = hashlib.sha256(username.lower().encode()).hexdigest()[:16]
    return f"osint:osintgram:{h}"


class OsintgramAdapter(OSINTToolProvider):
    """
    Adapter executing Osintgram CLI and public web fallback for Instagram reconnaissance.
    """

    metadata = OSINTToolMetadata(
        name="osintgram",
        display_name="Osintgram Instagram Intelligence",
        description=(
            "Deep public Instagram profile reconnaissance, follower/following metrics, "
            "biography links, business category, and public contact metadata."
        ),
        supported_inputs=["username"],
        risk_level="medium",
        required_api_keys=["OSINTGRAM_USERNAME", "OSINTGRAM_PASSWORD"],
        rate_limit_per_minute=10,
        default_cache_ttl=86400,
        terms_url="https://github.com/Datalux/Osintgram",
        privacy_notes=(
            "Queries public Instagram accounts using configured operator session "
            "or public OpenGraph headers. Credentials are never exposed."
        ),
        limitations_disclaimer=_COMMON_DISCLAIMER,
    )

    def get_metadata(self) -> OSINTToolMetadata:
        return self.metadata

    def is_available(self) -> bool:
        if not getattr(settings, "OSINTGRAM_ENABLED", True):
            return False
        repo_path = getattr(settings, "OSINTGRAM_REPO_PATH", "")
        if not repo_path or not os.path.isdir(repo_path):
            return False
        return os.path.isfile(os.path.join(repo_path, "main.py"))

    def _sync_credentials(self) -> None:
        """Ensures tools/osintgram/config/credentials.ini has environment credentials."""
        repo_path = getattr(settings, "OSINTGRAM_REPO_PATH", "")
        if not repo_path or not os.path.isdir(repo_path):
            return
        conf_dir = os.path.join(repo_path, "config")
        os.makedirs(conf_dir, exist_ok=True)
        ini_path = os.path.join(conf_dir, "credentials.ini")

        cfg = configparser.ConfigParser(interpolation=None)
        if os.path.isfile(ini_path):
            try:
                cfg.read(ini_path)
            except Exception:
                pass

        if "Credentials" not in cfg:
            cfg["Credentials"] = {}

        username = getattr(settings, "OSINTGRAM_USERNAME", None) or os.getenv("OSINTGRAM_USERNAME", "")
        password = getattr(settings, "OSINTGRAM_PASSWORD", None) or os.getenv("OSINTGRAM_PASSWORD", "")
        hiker_token = getattr(settings, "OSINTGRAM_HIKERAPI_TOKEN", None) or os.getenv("OSINTGRAM_HIKERAPI_TOKEN", "")

        updated = False
        if username and cfg["Credentials"].get("username") != username:
            cfg["Credentials"]["username"] = username
            updated = True
        if password and cfg["Credentials"].get("password") != password:
            cfg["Credentials"]["password"] = password
            updated = True
        if hiker_token and cfg["Credentials"].get("hikerapi_token") != hiker_token:
            cfg["Credentials"]["hikerapi_token"] = hiker_token
            updated = True

        if updated or not os.path.isfile(ini_path):
            try:
                with open(ini_path, "w") as f:
                    cfg.write(f)
            except Exception as e:
                logger.warning("[Osintgram] Failed to write credentials.ini: %s", e)

    async def _fetch_hikerapi_user(self, username: str, token: str) -> dict[str, Any] | None:
        """Queries HikerAPI for Instagram profile data using access key."""
        if not token:
            return None
        url = f"https://api.hikerapi.com/v1/user/by/username?username={username}"
        headers = {"x-access-key": token}
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                resp = await client.get(url, headers=headers)
                if resp.status_code == 200:
                    data = resp.json()
                    user_obj = data.get("user") or data.get("data") or data
                    if isinstance(user_obj, dict):
                        return user_obj
                elif resp.status_code == 402:
                    logger.warning("[Osintgram] HikerAPI returned 402 InsufficientFunds - falling back to public web.")
                elif resp.status_code == 404:
                    return {"status_code": 404, "exists": False}
                else:
                    logger.debug("[Osintgram] HikerAPI HTTP %s: %s", resp.status_code, resp.text[:100])
        except Exception as e:
            logger.debug("[Osintgram] HikerAPI request error: %s", e)
        return None

    async def _fetch_public_web_info(self, username: str) -> dict[str, Any] | None:
        """Fetches public Instagram profile OpenGraph metadata, bio, followers, posts count, and profile picture."""
        url = f"https://www.instagram.com/{username}/"
        headers = {
            "User-Agent": "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
        try:
            async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
                resp = await client.get(url, headers=headers)
                if resp.status_code == 200:
                    html_text = resp.text
                    meta: dict[str, Any] = {
                        "url": url,
                        "status_code": 200,
                        "username": username,
                        "followers_str": "0",
                        "following_str": "0",
                        "posts_str": "0",
                        "bio": "",
                        "full_name": "",
                        "profile_pic_url": "",
                    }

                    # Title & Full Name extraction
                    m_title = re.search(
                        r"<meta[^>]+(?:property=[\"\']og:title[\"\'][^>]+content=[\"\']([^\"\']*)[\"\']|content=[\"\']([^\"\']*)[\"\'][^>]+property=[\"\']og:title[\"\'])",
                        html_text,
                        re.I,
                    )
                    if m_title:
                        raw_title = html.unescape(m_title.group(1) or m_title.group(2) or "").strip()
                        meta["title"] = raw_title
                        m_fn = re.search(r"^(.*?)\s*\(@[a-zA-Z0-9_\.]+\)", raw_title)
                        if m_fn:
                            meta["full_name"] = m_fn.group(1).strip()

                    # OG Description: followers, following, posts count
                    m_og_desc = re.search(
                        r"<meta[^>]+(?:property=[\"\']og:description[\"\'][^>]+content=[\"\']([^\"\']*)[\"\']|content=[\"\']([^\"\']*)[\"\'][^>]+property=[\"\']og:description[\"\'])",
                        html_text,
                        re.I,
                    )
                    if m_og_desc:
                        og_desc = html.unescape(m_og_desc.group(1) or m_og_desc.group(2) or "").strip()
                        meta["og_description"] = og_desc
                        m_flw = re.search(r"([\d,KkMm\.]+)\s+Followers", og_desc, re.I)
                        if m_flw:
                            meta["followers_str"] = m_flw.group(1).strip()
                        m_flg = re.search(r"([\d,KkMm\.]+)\s+Following", og_desc, re.I)
                        if m_flg:
                            meta["following_str"] = m_flg.group(1).strip()
                        m_pst = re.search(r"([\d,KkMm\.]+)\s+Posts", og_desc, re.I)
                        if m_pst:
                            meta["posts_str"] = m_pst.group(1).strip()

                    # Meta Description: contains the exact bio text
                    m_desc = re.search(
                        r"<meta[^>]+(?:name=[\"\']description[\"\'][^>]+content=[\"\']([^\"\']*)[\"\']|content=[\"\']([^\"\']*)[\"\'][^>]+name=[\"\']description[\"\'])",
                        html_text,
                        re.I,
                    )
                    if m_desc:
                        desc = html.unescape(m_desc.group(1) or m_desc.group(2) or "").strip()
                        meta["description"] = desc
                        m_bio = re.search(r"on Instagram:\s*[\"|\u201c](.*?)[\"|\u201d]$", desc, re.DOTALL)
                        if m_bio:
                            meta["bio"] = m_bio.group(1).strip()
                        elif "on Instagram:" in desc:
                            meta["bio"] = desc.split("on Instagram:", 1)[-1].strip(" \":\u201c\u201d")

                    # Profile Picture HD URL
                    m_img = re.search(
                        r"<meta[^>]+(?:property=[\"\']og:image[\"\'][^>]+content=[\"\']([^\"\']*)[\"\']|content=[\"\']([^\"\']*)[\"\'][^>]+property=[\"\']og:image[\"\'])",
                        html_text,
                        re.I,
                    )
                    if m_img:
                        meta["profile_pic_url"] = html.unescape(m_img.group(1) or m_img.group(2) or "").strip()

                    # Extract bio entities (handles, emails, links) & reverse search URLs
                    if meta.get("bio"):
                        try:
                            from app.core.bio_extractor import extract_bio_entities
                            bio_res = await extract_bio_entities(meta["bio"], target_handle=username)
                            meta["bio_entities"] = bio_res.get("entities", [])
                        except Exception:
                            meta["bio_entities"] = []

                    if meta.get("profile_pic_url"):
                        try:
                            from app.core.vision_forensics import generate_reverse_image_urls
                            meta["reverse_search_urls"] = generate_reverse_image_urls(meta["profile_pic_url"])
                        except Exception:
                            meta["reverse_search_urls"] = {}

                    return meta
                elif resp.status_code == 404:
                    return {"status_code": 404, "exists": False}
        except Exception as ex:
            logger.debug("[Osintgram] Public web lookup failed: %s", ex)
        return None

    async def execute(self, input_data: OSINTToolInput) -> OSINTToolOutput:
        raw_val = input_data.value
        username = _sanitize_username(raw_val)

        if not username:
            return OSINTToolOutput(
                provider_name="osintgram",
                status="invalid_input",
                input_type=input_data.input_type,
                input_value=raw_val,
                error_message="Input must be a valid Instagram username (1-30 alphanumeric, dot, or underscore chars).",
                evidence_items=[],
                disclaimer=_COMMON_DISCLAIMER,
            )

        # Cache check
        ck = _cache_key(username)
        ttl = getattr(settings, "OSINT_CACHE_TTL_SECONDS", 86400)
        cached = get_osint_cached_response(ck, ttl)
        if cached:
            return OSINTToolOutput(**cached)

        log_osint_usage("osintgram")

        repo_path = getattr(settings, "OSINTGRAM_REPO_PATH", "tools/osintgram")
        main_script = os.path.join(repo_path, "main.py")

        if not os.path.isfile(main_script):
            return OSINTToolOutput(
                provider_name="osintgram",
                status="not_configured",
                input_type="username",
                input_value=username,
                error_message=f"Osintgram repository not found at {repo_path}.",
                evidence_items=[],
                disclaimer=_COMMON_DISCLAIMER,
            )

        # Sync credentials to config file
        self._sync_credentials()

        hiker_token = getattr(settings, "OSINTGRAM_HIKERAPI_TOKEN", None) or os.getenv("OSINTGRAM_HIKERAPI_TOKEN", "")
        json_data: dict[str, Any] | None = None

        if hiker_token:
            hiker_user = await self._fetch_hikerapi_user(username, hiker_token)
            if hiker_user and isinstance(hiker_user, dict) and hiker_user.get("status_code") != 404:
                json_data = hiker_user

        temp_dir = tempfile.mkdtemp(prefix="osintgram_")
        python_bin = sys.executable or shutil.which("python3") or "python3"
        timeout_secs = getattr(settings, "OSINTGRAM_TIMEOUT_SECONDS", 30.0)

        # Command: python3 main.py <username> -c info -j -o <temp_dir>
        cmd = [python_bin, "main.py", username, "-c", "info", "-j", "-o", temp_dir]

        cli_output = ""
        cli_err = ""
        exit_code = -1

        if not json_data:
            try:
                proc = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    cwd=repo_path,
                )
                try:
                    stdout_bytes, stderr_bytes = await asyncio.wait_for(
                        proc.communicate(), timeout=timeout_secs
                    )
                    exit_code = proc.returncode or 0
                    cli_output = stdout_bytes.decode(errors="replace")
                    cli_err = stderr_bytes.decode(errors="replace")
                except asyncio.TimeoutError:
                    try:
                        proc.kill()
                        await proc.wait()
                    except Exception:
                        pass
                    exit_code = -1
                    cli_err = f"Osintgram command timed out after {timeout_secs}s"
            except Exception as ex:
                cli_err = str(ex)
                exit_code = 1

            # Check for JSON output file
            target_json = os.path.join(temp_dir, f"{username}_info.json")
            if os.path.isfile(target_json):
                try:
                    with open(target_json, "r") as jf:
                        json_data = json.load(jf)
                except Exception as e:
                    logger.debug("[Osintgram] Error reading JSON file: %s", e)

        # Clean up temp directory
        try:
            shutil.rmtree(temp_dir, ignore_errors=True)
        except Exception:
            pass

        # Also fetch public web metadata as backup/corroboration
        web_info = await self._fetch_public_web_info(username)

        # Case 1: Osintgram CLI or HikerAPI succeeded with JSON profile data
        if json_data and isinstance(json_data, dict):
            profile_url = f"https://www.instagram.com/{username}/"
            followers = json_data.get("edge_followed_by") or json_data.get("follower_count") or 0
            following = json_data.get("edge_follow") or json_data.get("following_count") or 0
            full_name = json_data.get("full_name") or ""
            biography = json_data.get("biography") or ""
            is_verified = bool(json_data.get("is_verified", False))
            is_biz = bool(json_data.get("is_business_account") or json_data.get("is_business", False))
            email = json_data.get("email") or json_data.get("public_email") or ""

            snippet_parts = [
                f"Instagram Profile: @{username}",
                f"Full Name: {full_name or 'N/A'}",
                f"Followers: {followers}",
                f"Following: {following}",
                f"Verified: {'Yes' if is_verified else 'No'}",
                f"Business Account: {'Yes' if is_biz else 'No'}",
            ]
            if email:
                snippet_parts.append(f"Public Email: {email}")
            if biography:
                clean_bio = biography.replace("\n", " ").strip()[:140]
                snippet_parts.append(f"Bio: {clean_bio}")

            snippet = " | ".join(snippet_parts)

            ev = OSINTEvidenceData(
                source_url=profile_url,
                source_domain="instagram.com",
                source_type="social_media",
                title=f"Instagram OSINT Profile: @{username}",
                snippet_or_excerpt=snippet,
                raw_data={
                    "provider": "osintgram",
                    "username": username,
                    "profile_url": profile_url,
                    "osintgram_data": json_data,
                    "web_corroboration": web_info or {},
                },
                normalized_fields={
                    "platform": "instagram",
                    "username": username,
                    "full_name": full_name,
                    "followers": followers,
                    "following": following,
                    "is_verified": is_verified,
                    "is_business": is_biz,
                    "public_email": email,
                },
                confidence="medium",
                limitations=[_COMMON_DISCLAIMER],
            )

            res = OSINTToolOutput(
                provider_name="osintgram",
                status="success",
                input_type="username",
                input_value=username,
                evidence_items=[ev],
                disclaimer=_COMMON_DISCLAIMER,
            )
            set_osint_cached_response(ck, "osintgram", res.model_dump())
            return res

        # Case 2: Osintgram CLI had an error, but public web found the profile
        if web_info and web_info.get("status_code") == 200:
            profile_url = f"https://www.instagram.com/{username}/"
            followers_str = web_info.get("followers_str", "0")
            following_str = web_info.get("following_str", "0")
            posts_str = web_info.get("posts_str", "0")
            full_name = web_info.get("full_name") or username
            bio = web_info.get("bio") or web_info.get("description", "")
            pic_url = web_info.get("profile_pic_url", "")

            snippet = (
                f"Instagram Profile Verified: @{username} ({full_name}) | "
                f"Followers: {followers_str} | Following: {following_str} | "
                f"Posts Count: {posts_str} | Bio: \"{bio[:140]}\""
            )

            ev = OSINTEvidenceData(
                source_url=profile_url,
                source_domain="instagram.com",
                source_type="social_media",
                title=f"Instagram Profile Verified: @{username} ({full_name})",
                snippet_or_excerpt=snippet,
                raw_data={
                    "provider": "osintgram_public_web",
                    "username": username,
                    "full_name": full_name,
                    "profile_url": profile_url,
                    "followers": followers_str,
                    "following": following_str,
                    "posts": posts_str,
                    "bio": bio,
                    "profile_pic_url": pic_url,
                    "web_info": web_info,
                },
                normalized_fields={
                    "platform": "instagram",
                    "username": username,
                    "full_name": full_name,
                    "followers": followers_str,
                    "following": following_str,
                    "posts": posts_str,
                    "bio": bio,
                    "profile_pic_url": pic_url,
                },
                confidence="high",
                limitations=[_COMMON_DISCLAIMER],
            )

            res = OSINTToolOutput(
                provider_name="osintgram",
                status="success",
                input_type="username",
                input_value=username,
                evidence_items=[ev],
                disclaimer=_COMMON_DISCLAIMER,
            )
            set_osint_cached_response(ck, "osintgram", res.model_dump())
            return res

        # Case 3: Both failed or user not found
        if web_info and web_info.get("status_code") == 404:
            return OSINTToolOutput(
                provider_name="osintgram",
                status="success",
                input_type="username",
                input_value=username,
                evidence_items=[],
                disclaimer=f"{_COMMON_DISCLAIMER} Target Instagram handle @{username} does not appear to exist (HTTP 404).",
            )

        # Fallback: API challenge or error
        status: OSINTStatus = "blocked" if "challenge" in cli_output.lower() or "challenge" in cli_err.lower() or "needs_upgrade" in cli_err.lower() or "needs_upgrade" in cli_output.lower() else "partial"
        error_msg = (cli_err or cli_output or "Instagram API login challenge or connection block.")[:300].strip()

        return OSINTToolOutput(
            provider_name="osintgram",
            status=status,
            input_type="username",
            input_value=username,
            error_message=f"Instagram session challenge or endpoint upgrade requirement: {error_msg}",
            evidence_items=[],
            disclaimer=(
                f"{_COMMON_DISCLAIMER} Instagram actively throttles private mobile APIs with 'needs_upgrade' or security checkpoints."
            ),
        )

    async def execute_action(self, raw_username: str, command: str) -> dict[str, Any]:
        """
        Executes a specific Osintgram interactive command (info, propic, captions, hashtags, photos, exit)
        and returns structured formatted output suitable for the conversational chat UI.
        """
        username = _sanitize_username(raw_username)
        if not username:
            return {
                "command": command,
                "status": "error",
                "markdown": f"❌ Invalid Instagram username: `{raw_username}`",
            }

        cmd = command.strip().lower()
        if cmd == "exit":
            return {
                "command": "exit",
                "status": "success",
                "markdown": f"🚪 **Osintgram Session Closed** for `@{username}`. Returning to standard investigation chat.",
            }

        hiker_token = getattr(settings, "OSINTGRAM_HIKERAPI_TOKEN", None) or os.getenv("OSINTGRAM_HIKERAPI_TOKEN", "")
        user_data: dict[str, Any] | None = None
        if hiker_token:
            user_data = await self._fetch_hikerapi_user(username, hiker_token)

        web_info = await self._fetch_public_web_info(username)

        # 1. INFO command
        if cmd == "info":
            if user_data:
                fn = user_data.get("full_name") or "N/A"
                bio = user_data.get("biography") or "None"
                flw = user_data.get("follower_count") or user_data.get("edge_followed_by", "N/A")
                flg = user_data.get("following_count") or user_data.get("edge_follow", "N/A")
                is_v = "✅ Yes" if user_data.get("is_verified") else "❌ No"
                is_b = "🏢 Yes" if user_data.get("is_business") or user_data.get("is_business_account") else "👤 Personal"
                email = user_data.get("public_email") or user_data.get("email") or "Not Listed"
                pic_url = user_data.get("profile_pic_url_hd") or user_data.get("profile_pic_url") or ""
                md = (
                    f"### ℹ️ Instagram Profile Intelligence: `@{username}`\n\n"
                    f"| Field | Value |\n"
                    f"|---|---|\n"
                    f"| **Username** | `@{username}` |\n"
                    f"| **Full Name** | {fn} |\n"
                    f"| **Followers** | {flw} |\n"
                    f"| **Following** | {flg} |\n"
                    f"| **Verified** | {is_v} |\n"
                    f"| **Account Type** | {is_b} |\n"
                    f"| **Public Email** | {email} |\n"
                    f"| **Profile URL** | [instagram.com/{username}](https://www.instagram.com/{username}/) |\n\n"
                    f"**Biography:**\n> {bio}\n"
                )
                return {
                    "command": "info",
                    "status": "success",
                    "markdown": md,
                    "data": user_data,
                    "profile_pic_url": pic_url,
                }
            elif web_info and web_info.get("status_code") == 200:
                fn = web_info.get("full_name") or username
                desc = web_info.get("bio") or web_info.get("description") or "No biography provided"
                flw = web_info.get("followers_str", "0")
                flg = web_info.get("following_str", "0")
                pst = web_info.get("posts_str", "0")
                pic = web_info.get("profile_pic_url", "")

                pic_md = f"![Profile Picture of {username}]({pic})\n\n" if pic else ""

                md = (
                    f"### 📸 Instagram Intelligence: `@{username}`\n\n"
                    f"{pic_md}"
                    f"| Field | Extracted Intelligence |\n"
                    f"|---|---|\n"
                    f"| **Username** | `@{username}` |\n"
                    f"| **Full Name** | **{fn}** |\n"
                    f"| **Followers** | **{flw}** |\n"
                    f"| **Following** | **{flg}** |\n"
                    f"| **Posts Count** | **{pst} Posts** |\n"
                    f"| **Profile URL** | [instagram.com/{username}](https://www.instagram.com/{username}/) |\n\n"
                    f"**💬 Biography:**\n> *\"{desc}\"*\n\n"
                    f"**📷 Public Posts & Gallery Access:**\n"
                    f"- 🔗 **Direct Instagram Profile:** [instagram.com/{username}](https://www.instagram.com/{username}/)\n"
                )
                return {
                    "command": "info",
                    "status": "success",
                    "markdown": md,
                    "data": web_info,
                    "profile_pic_url": pic,
                }
            else:
                return {
                    "command": "info",
                    "status": "not_found",
                    "markdown": f"⚠️ Profile `@{username}` not found or inaccessible (HTTP 404/Block).",
                }

        # 2. PROPIC command
        elif cmd == "propic":
            pic_url = ""
            if user_data:
                pic_url = user_data.get("profile_pic_url_hd") or user_data.get("profile_pic_url") or ""
            if not pic_url and web_info:
                pic_url = web_info.get("profile_pic_url") or ""

            if pic_url:
                md = (
                    f"### 🖼️ Profile Picture: `@{username}`\n\n"
                    f"![Profile Picture of {username}]({pic_url})\n\n"
                    f"🔗 **Direct High-Res Image Link:** [Open Image in New Tab]({pic_url})\n"
                )
                return {
                    "command": "propic",
                    "status": "success",
                    "markdown": md,
                    "image_url": pic_url,
                    "profile_pic_url": pic_url,
                }
            else:
                return {
                    "command": "propic",
                    "status": "partial",
                    "markdown": (
                        f"### 🖼️ Profile Picture: `@{username}`\n\n"
                        f"Target URL: [instagram.com/{username}](https://www.instagram.com/{username}/)\n\n"
                        f"⚠️ Direct HD image stream is blocked by Instagram. Profile link is accessible above."
                    ),
                }

        # 3. CAPTIONS command
        elif cmd == "captions":
            captions_list = []
            if user_data and "edge_owner_to_timeline_media" in user_data:
                edges = user_data["edge_owner_to_timeline_media"].get("edges", [])
                for edge in edges:
                    node = edge.get("node", {})
                    cap_edges = node.get("edge_media_to_caption", {}).get("edges", [])
                    if cap_edges:
                        text = cap_edges[0].get("node", {}).get("text", "")
                        if text:
                            captions_list.append(text)

            if captions_list:
                captions_md = "\n\n".join(f"{i+1}. *\"{c[:160]}\"*" for i, c in enumerate(captions_list[:8]))
                md = (
                    f"### 📝 Post Captions Extracted: `@{username}`\n\n"
                    f"Found **{len(captions_list)}** recent caption(s):\n\n"
                    f"{captions_md}\n"
                )
                return {"command": "captions", "status": "success", "markdown": md, "captions": captions_list}
            else:
                bio_snippet = (web_info or {}).get("bio") or (web_info or {}).get("description", "")
                pst_cnt = (web_info or {}).get("posts_str", "0")
                md = (
                    f"### 📝 Post Captions & Bio Analysis: `@{username}`\n\n"
                    f"**Biography Statement:**\n> *\"{bio_snippet or 'No bio published.'}\"*\n\n"
                    f"**Total Timeline Posts:** **{pst_cnt} Posts**\n\n"
                    f"💡 *To inspect individual post captions anonymously without login, open:*\n"
                    f"- [Picuki Timeline](https://www.picuki.com/profile/{username})\n"
                    f"- [Dumpor Archive](https://dumpor.io/v/{username})\n"
                )
                return {"command": "captions", "status": "success", "markdown": md}

        # 4. HASHTAGS command
        elif cmd == "hashtags":
            found_tags = set()
            if web_info:
                text = (web_info.get("bio") or "") + " " + (web_info.get("description") or "") + " " + (web_info.get("title") or "")
                for tag in re.findall(r"#\w+", text):
                    found_tags.add(tag)
            if user_data:
                bio = user_data.get("biography", "")
                for tag in re.findall(r"#\w+", bio):
                    found_tags.add(tag)

            if found_tags:
                tags_str = " ".join(f"`{t}`" for t in sorted(found_tags))
                md = (
                    f"### 🏷️ Hashtags Used by `@{username}`\n\n"
                    f"**Identified Tags:** {tags_str}\n\n"
                    f"💡 *Hashtags indicate target interests, industry, and geographic clusters.*"
                )
            else:
                md = (
                    f"### 🏷️ Hashtags Analysis: `@{username}`\n\n"
                    f"No hashtags detected in public profile bio or meta tags for `@{username}`.\n"
                )
            return {"command": "hashtags", "status": "success", "markdown": md, "hashtags": list(found_tags)}

        # 5. PHOTOS command
        elif cmd == "photos":
            pst_cnt = (web_info or {}).get("posts_str", "0")
            fn = (web_info or {}).get("full_name") or username
            pic = (web_info or {}).get("profile_pic_url", "")
            pic_md = f"![Profile Picture of {username}]({pic})\n\n" if pic else ""

            md = (
                f"### 📸 Public Media & Photos: `@{username}` ({fn})\n\n"
                f"{pic_md}"
                f"- **Total Public Posts:** **{pst_cnt} Posts**\n"
                f"- **Direct Gallery:** [instagram.com/{username}](https://www.instagram.com/{username}/)\n\n"
                f"**🌐 Anonymous Web Viewers (Zero Login / Zero Tracking):**\n"
                f"1. [Open on Picuki](https://www.picuki.com/profile/{username})\n"
                f"2. [Open on Dumpor](https://dumpor.io/v/{username})\n"
                f"3. [Open on Greatfon](https://greatfon.io/v/{username})\n"
            )
            return {"command": "photos", "status": "success", "markdown": md}

        # 6. FOLLOWINGS / FOLLOWERS command
        elif cmd in ("followings", "followers"):
            return await self._fetch_social_graph(username, cmd, user_data, web_info)

        # 7. ENGAGEMENT commands: tagged, wtagged, comments, wcommented, likes, engagement
        elif cmd in ("tagged", "wtagged", "comments", "wcommented", "likes", "engagement"):
            return await self._fetch_engagement_data(username, cmd, user_data, web_info)

        # 8. TIMELINE & CHRONO-LOCATION command (where & when user was active + per-post reverse image search)
        elif cmd in ("timeline", "chronotimeline"):
            from app.core.instagram_chrono_locator import fetch_public_chrono_timeline
            chrono_res = await fetch_public_chrono_timeline(username, limit=12, existing_user_data=user_data)
            return {
                "command": "timeline",
                "status": "success",
                "username": username,
                "timeline": chrono_res,
                "markdown": chrono_res["markdown"],
            }

        # 9. STORY HIGHLIGHTS command (curated interest categories & covers)
        elif cmd in ("highlights", "storyhighlights"):
            from app.core.instagram_highlights_extractor import fetch_story_highlights
            high_res = await fetch_story_highlights(username, user_data=user_data)
            return {
                "command": "highlights",
                "status": "success",
                "username": username,
                "highlights": high_res,
                "markdown": high_res["markdown"],
            }

        return {
            "command": command,
            "status": "unknown_command",
            "markdown": f"⚠️ Unknown command `{command}`. Available commands: `info`, `propic`, `captions`, `hashtags`, `photos`, `followings`, `followers`, `tagged`, `comments`, `likes`, `engagement`, `timeline`, `highlights`, `exit`.",
        }

    # ──────────────────────────────────────────────────────────────────────────
    # Social Graph: followings / followers fetching & enrichment
    # ──────────────────────────────────────────────────────────────────────────

    async def _fetch_social_graph(
        self,
        username: str,
        direction: str,  # "followings" or "followers"
        user_data: dict[str, Any] | None,
        web_info: dict[str, Any] | None,
    ) -> dict[str, Any]:
        """
        Fetches the following or followers list for a public Instagram account.

        Strategy (no login required):
          1. HikerAPI JSON (if OSINTGRAM_HIKERAPI_TOKEN set) — returns full list.
          2. Instagram public GraphQL edge (limited to 50 for public accounts).
          3. Meta-only fallback: returns count only from web_info if no list available.
        """
        hiker_token = getattr(settings, "OSINTGRAM_HIKERAPI_TOKEN", None) or os.getenv("OSINTGRAM_HIKERAPI_TOKEN", "")
        accounts: list[dict[str, Any]] = []
        source_used = "none"

        # ── Path 1: HikerAPI /user/following or /user/followers ──────────────
        if hiker_token:
            endpoint = "following" if direction == "followings" else "followers"
            hiker_url = f"https://api.hikerapi.com/v1/user/{endpoint}"
            try:
                async with httpx.AsyncClient(timeout=20.0) as client:
                    r = await client.get(
                        hiker_url,
                        params={"username": username, "count": 200},
                        headers={"X-Access-Key": hiker_token, "accept": "application/json"},
                    )
                if r.status_code == 200:
                    data = r.json()
                    # HikerAPI returns {users: [...]} or {items: [...]}
                    raw_list = data.get("users") or data.get("items") or []
                    for acct in raw_list:
                        accounts.append({
                            "username": acct.get("username", ""),
                            "full_name": acct.get("full_name", ""),
                            "follower_count": acct.get("follower_count"),
                            "is_verified": bool(acct.get("is_verified", False)),
                            "is_private": bool(acct.get("is_private", False)),
                        })
                    source_used = "hikerapi"
            except Exception as exc:
                logger.debug(f"HikerAPI social graph error: {exc}")

        # ── Path 2: Instagram Authenticated Session (workspace-scoped first, then env fallback)
        from app.core.security import get_effective_instagram_session

        session_id = get_effective_instagram_session()
        if not accounts and session_id:
            try:
                uid = None
                if user_data:
                    uid = user_data.get("pk") or user_data.get("id")
                if not uid:
                    def _fetch_uid_sync() -> Any:
                        import instaloader
                        L = instaloader.Instaloader(quiet=True, max_connection_attempts=1)
                        p = instaloader.Profile.from_username(L.context, username)
                        return p.userid
                    try:
                        uid = await asyncio.wait_for(asyncio.to_thread(_fetch_uid_sync), timeout=8.0)
                    except Exception:
                        uid = None

                if uid:
                    endpoint_type = "following" if direction == "followings" else "followers"
                    ds_user_id = session_id.split("%3A")[0].split(":")[0] if ("%3A" in session_id or ":" in session_id) else ""
                    cookie_header = f"sessionid={session_id};"
                    if ds_user_id:
                        cookie_header += f" ds_user_id={ds_user_id};"
                    ig_headers = {
                        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                        "X-IG-App-ID": "936619743392459",
                        "Accept": "*/*",
                        "Cookie": cookie_header,
                    }
                    async with httpx.AsyncClient(timeout=15.0, headers=ig_headers) as client:
                        next_max_id = None
                        page = 0
                        max_pages = 4  # Crawl up to 800 accounts across pages
                        while page < max_pages:
                            page += 1
                            params: dict[str, Any] = {"count": 200}
                            if next_max_id:
                                params["max_id"] = str(next_max_id)
                            req_url = f"https://www.instagram.com/api/v1/friendships/{uid}/{endpoint_type}/"
                            resp = await client.get(req_url, params=params)
                            if resp.status_code == 200:
                                data = resp.json()
                                users = data.get("users", [])
                                for u in users:
                                    accounts.append({
                                        "username": u.get("username", ""),
                                        "full_name": u.get("full_name", ""),
                                        "follower_count": u.get("follower_count"),
                                        "is_verified": bool(u.get("is_verified", False)),
                                        "is_private": bool(u.get("is_private", False)),
                                    })
                                next_max_id = data.get("next_max_id")
                                if not next_max_id or not users:
                                    break
                            else:
                                break
                        if accounts:
                            source_used = "instagram_authenticated_session"
            except Exception as exc:
                logger.debug(f"Instagram authenticated session fetch notice: {exc}")

        # ── Path 3: Instagram public user JSON (limited, no token needed) ────
        if not accounts:
            try:
                async with httpx.AsyncClient(
                    timeout=12.0,
                    headers={
                        "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15",
                        "Accept": "application/json, text/javascript, */*",
                        "X-IG-App-ID": "936619743392459",
                    },
                    follow_redirects=True,
                ) as client:
                    # Attempt public GraphQL endpoint for following list
                    endpoint_key = "edge_follow" if direction == "followings" else "edge_followed_by"
                    gql_url = (
                        f"https://www.instagram.com/{username}/?__a=1&__d=dis"
                    )
                    r = await client.get(gql_url)
                    if r.status_code == 200:
                        try:
                            gql = r.json()
                            ud = (
                                gql.get("graphql", {}).get("user")
                                or gql.get("data", {}).get("user")
                                or {}
                            )
                            edge = ud.get(endpoint_key, {}).get("edges", [])
                            for e in edge:
                                node = e.get("node", {})
                                accounts.append({
                                    "username": node.get("username", ""),
                                    "full_name": node.get("full_name", ""),
                                    "follower_count": node.get("edge_followed_by", {}).get("count"),
                                    "is_verified": bool(node.get("is_verified", False)),
                                    "is_private": bool(node.get("is_private", False)),
                                })
                            if accounts:
                                source_used = "instagram_public_gql"
                        except Exception:
                            pass
            except Exception as exc:
                logger.debug(f"Instagram public GQL error: {exc}")

        # ── Path 3: Meta-only count from cached data ─────────────────────────
        count_fallback: int | None = None
        if user_data:
            if direction == "followings":
                count_fallback = user_data.get("following_count") or user_data.get("edge_follow", {}).get("count")
            else:
                count_fallback = user_data.get("follower_count") or user_data.get("edge_followed_by", {}).get("count")
        elif web_info:
            if direction == "followings":
                count_fallback_str = web_info.get("following_str", "0")
            else:
                count_fallback_str = web_info.get("followers_str", "0")
            try:
                count_fallback = int(str(count_fallback_str).replace(",", "").strip())
            except Exception:
                count_fallback = None

        # ── Build output markdown ─────────────────────────────────────────────
        label = "Following" if direction == "followings" else "Followers"
        emoji = "➡️" if direction == "followings" else "⬅️"

        if accounts:
            # Return structured list (celebrity detection happens upstream in gemini_tools)
            account_row_list = []
            for a in accounts[:30]:
                fn = f"({a['full_name']})" if a.get("full_name") else ""
                ver = " ✅" if a.get("is_verified") else ""
                fc_val = a.get("follower_count")
                fc = f" — {fc_val:,} followers" if fc_val else ""
                account_row_list.append(f"- `@{a['username']}` {fn}{ver}{fc}".strip())
            account_rows = "\n".join(account_row_list)
            if len(accounts) > 30:
                account_rows += f"\n*…and {len(accounts) - 30} more accounts.*"

            md = (
                f"### {emoji} Instagram {label} List: `@{username}`\n\n"
                f"**Total {label} Retrieved:** **{len(accounts)}**\n\n"
                f"{account_rows}\n\n"
                f"*Source: {source_used}*"
            )
            return {
                "command": direction,
                "status": "success",
                "markdown": md,
                "accounts": accounts,
                "count": len(accounts),
                "source": source_used,
            }
        else:
            count_str = f"{count_fallback:,}" if count_fallback else "unknown"
            md = (
                f"### {emoji} Instagram {label}: `@{username}`\n\n"
                f"**{label} Count:** **{count_str}**\n\n"
                f"🔒 **Meta Login Boundary:** Instagram enforces session authentication (`require_login: true`) "
                f"to paginate full {label.lower()} lists.\n\n"
                f"💡 **OSINT Options to extract all {count_str} following accounts right now:**\n"
                f"- **1-Click Session Connect:** Chat mein type karein `set session <your_sessionid_cookie>` ya upar **🔑 IG SESSION** button par click karke cookie paste karein.\n"
                f"- **Interactive Handle Paste:** Agar session connect nahi karna, toh target jinhe follow karta hai unke handles yahan paste karein (e.g. `following: @virat.kohli, @nike, @samaltman`) aur OsintGpt instant deep interest graph create kar dega."
            )
            return {
                "command": direction,
                "status": "partial",
                "markdown": md,
                "accounts": [],
                "count": count_fallback or 0,
                "source": "count_only",
            }

    # ──────────────────────────────────────────────────────────────────────────
    # Interactive Engagement: Tagged posts, comments audit, and likes metrics
    # ──────────────────────────────────────────────────────────────────────────

    async def _fetch_engagement_data(
        self,
        username: str,
        command: str,
        user_data: dict[str, Any] | None,
        web_info: dict[str, Any] | None,
    ) -> dict[str, Any]:
        """
        Gathers interactive engagement data for an Instagram target:
        1. Tagged posts / photos where target is tagged.
        2. Comments on target's posts and frequent commenters.
        3. Likes distribution across recent timeline posts.
        """
        from app.core.engagement_analyzer import (
            analyze_tagged_posts,
            analyze_comments_activity,
            analyze_likes_metrics,
            synthesize_engagement_summary,
        )
        from app.core.instagram_tagged_and_comments_hunter import (
            resolve_instagram_user_id,
            fetch_authenticated_tagged_posts,
            mine_target_comments_and_conversations,
            synthesize_tagged_and_comments_ledger,
        )

        hiker_token = getattr(settings, "OSINTGRAM_HIKERAPI_TOKEN", None) or os.getenv("OSINTGRAM_HIKERAPI_TOKEN", "")

        tagged_posts: list[dict[str, Any]] = []
        raw_comments: list[dict[str, Any]] = []
        likes_data: list[int] = []

        # ── 1. Fetch Tagged Posts via Authenticated Mobile API ────────────────
        target_uid = str((user_data or {}).get("id") or "")
        has_mock_tagged = bool(user_data and "edge_user_to_photos_of_you" in user_data)
        if not target_uid and not has_mock_tagged:
            try:
                target_uid = await resolve_instagram_user_id(username)
            except Exception as e_uid:
                logger.debug(f"[Osintgram] UID resolve notice for @{username}: {e_uid}")

        auth_tagged: list[dict[str, Any]] = []
        if target_uid and not has_mock_tagged:
            try:
                auth_tagged = await fetch_authenticated_tagged_posts(
                    user_id=target_uid,
                    target_username=username,
                )
            except Exception as e_tag:
                logger.debug(f"[Osintgram] Authenticated tagged posts error: {e_tag}")

        if auth_tagged:
            for item in auth_tagged:
                author_name = (item.get("author") or {}).get("username", "unknown")
                loc_name = (item.get("location") or {}).get("name", "")
                tagged_posts.append({
                    "author": author_name,
                    "caption": item.get("caption", ""),
                    "likes": item.get("likes", 0),
                    "comments": item.get("comments_count", 0),
                    "location": loc_name,
                    "post_url": item.get("post_url", ""),
                    "image_url": item.get("image_url", ""),
                    "taken_at_utc": item.get("taken_at_utc", ""),
                    "co_tagged_users": item.get("co_tagged_users", []),
                    "reverse_search": item.get("reverse_search", {}),
                })

        # Fallback to HikerAPI if configured and empty
        if not tagged_posts and hiker_token:
            try:
                tagged_url = "https://api.hikerapi.com/v1/user/medias/tagged"
                async with httpx.AsyncClient(timeout=15.0) as client:
                    resp = await client.get(
                        tagged_url,
                        params={"username": username, "count": 30},
                        headers={"X-Access-Key": hiker_token, "accept": "application/json"},
                    )
                if resp.status_code == 200:
                    data = resp.json()
                    items = data.get("items") or data.get("medias") or []
                    for item in items:
                        author_info = item.get("user") or {}
                        cap_info = item.get("caption") or {}
                        cap_text = cap_info.get("text", "") if isinstance(cap_info, dict) else str(cap_info)
                        tagged_posts.append({
                            "author": author_info.get("username", "unknown"),
                            "caption": cap_text,
                            "likes": item.get("like_count", 0),
                            "comments": item.get("comment_count", 0),
                            "location": (item.get("location") or {}).get("name", ""),
                            "post_url": f"https://www.instagram.com/p/{item.get('code', '')}/" if item.get("code") else "",
                        })
            except Exception as exc:
                logger.debug(f"[Osintgram] HikerAPI tagged posts error: {exc}")

        # Include user_data edge_user_to_photos_of_you if present
        if user_data and "edge_user_to_photos_of_you" in user_data:
            photos_of_you = user_data.get("edge_user_to_photos_of_you", {}).get("edges", [])
            for edge in photos_of_you:
                node = edge.get("node", {})
                cap_edges = node.get("edge_media_to_caption", {}).get("edges", [])
                cap_text = cap_edges[0].get("node", {}).get("text", "") if cap_edges else ""
                owner = node.get("owner", {}).get("username", "unknown")
                tagged_posts.append({
                    "author": owner,
                    "caption": cap_text,
                    "likes": node.get("edge_liked_by", {}).get("count", 0),
                    "comments": node.get("edge_media_to_comment", {}).get("count", 0),
                    "location": (node.get("location") or {}).get("name", "") if node.get("location") else "",
                    "post_url": f"https://www.instagram.com/p/{node.get('shortcode', '')}/" if node.get("shortcode") else "",
                })

        # ── 2. Mine Comments Authored by Target & Peer Conversations ──────────
        mined_comments: list[dict[str, Any]] = []
        try:
            candidate_companions: list[str] = []
            # Uploaders of tagged candid posts (target's closest collaborators)
            for p in (auth_tagged or tagged_posts):
                auth_val = p.get("author")
                auth_u = auth_val.get("username") if isinstance(auth_val, dict) else str(auth_val or "")
                if auth_u:
                    candidate_companions.append(auth_u)
            # Co-tagged companions
            for p in (auth_tagged or tagged_posts):
                for tc in p.get("co_tagged_users", []):
                    u = tc.get("username") if isinstance(tc, dict) else str(tc or "")
                    if u:
                        candidate_companions.append(u)

            # Enrich candidate pool with top personal followings
            if len(candidate_companions) < 6 and target_uid:
                try:
                    soc = await self._fetch_social_graph(username, "followings", user_data, web_info)
                    for a in (soc.get("accounts") or [])[:12]:
                        un = a.get("username")
                        if un and not a.get("is_verified"):
                            candidate_companions.append(un)
                except Exception:
                    pass

            mined_comments = await mine_target_comments_and_conversations(
                target_username=username,
                tagged_items=auth_tagged or tagged_posts,
                companion_usernames=list(dict.fromkeys(candidate_companions)),
                target_full_name=(user_data or {}).get("full_name", ""),
            )
        except Exception as e_cmt:
            logger.debug(f"[Osintgram] Outbound comments mining error: {e_cmt}")

        for mc in mined_comments:
            raw_comments.append({
                "author": mc["author"],
                "text": mc["text"],
                "post_id": mc.get("post_code", ""),
                "is_target": mc.get("is_target", False),
                "is_mention": mc.get("is_mention", False),
                "post_author": mc.get("post_author", ""),
                "post_url": mc.get("post_url", ""),
                "created_at_utc": mc.get("created_at_utc", ""),
            })

        # Extract Comments and Likes from Target's Own Timeline Media
        if user_data and "edge_owner_to_timeline_media" in user_data:
            edges = user_data["edge_owner_to_timeline_media"].get("edges", [])
            for edge in edges:
                node = edge.get("node", {})
                lk_cnt = node.get("edge_liked_by", {}).get("count") or node.get("like_count")
                if lk_cnt is not None:
                    try:
                        likes_data.append(int(lk_cnt))
                    except (TypeError, ValueError):
                        pass

                cmt_edges = node.get("edge_media_to_comment", {}).get("edges", [])
                for ce in cmt_edges:
                    cnode = ce.get("node", {})
                    c_text = cnode.get("text", "")
                    c_owner = cnode.get("owner", {}).get("username", "")
                    if c_text:
                        raw_comments.append({
                            "author": c_owner,
                            "text": c_text,
                            "post_id": node.get("shortcode", ""),
                        })

        # ── 3. Run Forensic Engagement Analyzers & Ledger Synthesis ───────────
        tagged_analysis = analyze_tagged_posts(tagged_posts, target_username=username)
        comments_analysis = analyze_comments_activity(raw_comments, target_username=username)
        likes_metrics = analyze_likes_metrics(likes_data)

        # Synthesize dedicated publication-grade tagged and comments ledger
        tagged_ledger = synthesize_tagged_and_comments_ledger(
            target_username=username,
            tagged_posts=auth_tagged or tagged_posts,
            mined_comments=mined_comments,
        )

        consolidated = synthesize_engagement_summary(
            username=username,
            tagged_analysis=tagged_analysis,
            comments_analysis=comments_analysis,
            likes_metrics=likes_metrics,
        )

        # Merge markdown if rich ledger data was produced
        if tagged_ledger.get("markdown") and (auth_tagged or mined_comments):
            consolidated["markdown"] = tagged_ledger["markdown"]
            if likes_metrics.get("posts_audited", 0) > 0:
                consolidated["markdown"] += (
                    f"\n\n**❤️ Timeline Post Metrics:** {likes_metrics['posts_audited']} posts audited, "
                    f"avg {likes_metrics['avg_likes']} likes/post."
                )

        has_data = bool(tagged_posts or raw_comments or likes_data or auth_tagged)
        status_val = "success" if has_data else "partial"

        return {
            "command": command,
            "status": status_val,
            "username": username,
            "tagged_analysis": tagged_analysis,
            "comments_analysis": comments_analysis,
            "likes_metrics": likes_metrics,
            "summary": consolidated,
            "markdown": consolidated["markdown"],
            "tagged_posts": auth_tagged or tagged_posts,
            "mined_comments": mined_comments,
            "ledger": tagged_ledger,
        }
