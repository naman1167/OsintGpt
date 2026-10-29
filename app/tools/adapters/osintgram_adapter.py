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
        """Fetches public Instagram profile OpenGraph metadata as corroboration or fallback."""
        url = f"https://www.instagram.com/{username}/"
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
        try:
            async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
                resp = await client.get(url, headers=headers)
                if resp.status_code == 200:
                    html = resp.text[:65536]
                    meta: dict[str, Any] = {"url": url, "status_code": 200}
                    m_title = re.search(r'<meta[^>]+(?:property|name)=["\']og:title["\'][^>]+content=["\']([^"\']*)["\']', html, re.I)
                    if m_title:
                        meta["title"] = m_title.group(1).strip()
                    m_desc = re.search(r'<meta[^>]+(?:property|name)=["\']og:description["\'][^>]+content=["\']([^"\']*)["\']', html, re.I)
                    if m_desc:
                        desc = m_desc.group(1).strip()
                        meta["description"] = desc
                        parts = [p.strip() for p in desc.split("-")[0].split(",") if p.strip()]
                        for p in parts:
                            if "Follower" in p:
                                meta["followers_str"] = p.replace("Followers", "").replace("Follower", "").strip()
                            elif "Following" in p:
                                meta["following_str"] = p.replace("Following", "").strip()
                            elif "Post" in p:
                                meta["posts_str"] = p.replace("Posts", "").replace("Post", "").strip()
                    m_img = re.search(r'<meta[^>]+(?:property|name)=["\']og:image["\'][^>]+content=["\']([^"\']*)["\']', html, re.I)
                    if m_img:
                        meta["profile_pic_url"] = m_img.group(1).strip()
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

        repo_path = getattr(settings, "OSINTGRAM_REPO_PATH", "/Users/namansethi/Desktop/Osint_Gpt/tools/osintgram")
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
            followers_str = web_info.get("followers_str", "Unspecified")
            following_str = web_info.get("following_str", "Unspecified")
            title = web_info.get("title") or f"@{username} on Instagram"
            desc = web_info.get("description", "")

            snippet = f"Instagram Public Profile: @{username} | Title: {title} | Stats: {followers_str} followers, {following_str} following | Bio: {desc[:140]}"

            ev = OSINTEvidenceData(
                source_url=profile_url,
                source_domain="instagram.com",
                source_type="social_media",
                title=f"Instagram Profile Verified: @{username}",
                snippet_or_excerpt=snippet,
                raw_data={
                    "provider": "osintgram_public_web",
                    "username": username,
                    "profile_url": profile_url,
                    "web_info": web_info,
                    "osintgram_cli_notice": "Osintgram CLI session required upgrade; public web metadata preserved.",
                },
                normalized_fields={
                    "platform": "instagram",
                    "username": username,
                    "followers": followers_str,
                    "following": following_str,
                    "bio": desc,
                },
                confidence="low",
                limitations=[_COMMON_DISCLAIMER],
            )

            res = OSINTToolOutput(
                provider_name="osintgram",
                status="partial",
                input_type="username",
                input_value=username,
                evidence_items=[ev],
                disclaimer=(
                    f"{_COMMON_DISCLAIMER} Public Instagram profile verified via web metadata. "
                    "Private API session indicated mobile upgrade/challenge requirement."
                ),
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
                return {"command": "info", "status": "success", "markdown": md, "data": user_data}
            elif web_info and web_info.get("status_code") == 200:
                title = web_info.get("title", f"@{username} on Instagram")
                desc = web_info.get("description", "No description available")
                flw = web_info.get("followers_str", "Public")
                flg = web_info.get("following_str", "Public")
                md = (
                    f"### ℹ️ Instagram Profile Intelligence: `@{username}` (Web Source)\n\n"
                    f"| Field | Value |\n"
                    f"|---|---|\n"
                    f"| **Username** | `@{username}` |\n"
                    f"| **Title** | {title} |\n"
                    f"| **Followers** | {flw} |\n"
                    f"| **Following** | {flg} |\n"
                    f"| **Profile URL** | [instagram.com/{username}](https://www.instagram.com/{username}/) |\n\n"
                    f"**Biography Snippet:**\n> {desc}\n"
                )
                return {"command": "info", "status": "success", "markdown": md, "data": web_info}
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
                    f"🔗 **Direct Image URL:** [Open HD Image]({pic_url})\n\n"
                    f"💡 *Tip: You can use reverse image search on this photo to find matching profiles on other networks.*"
                )
                return {"command": "propic", "status": "success", "markdown": md, "image_url": pic_url}
            else:
                return {
                    "command": "propic",
                    "status": "partial",
                    "markdown": (
                        f"### 🖼️ Profile Picture: `@{username}`\n\n"
                        f"Target URL: [instagram.com/{username}](https://www.instagram.com/{username}/)\n\n"
                        f"⚠️ Direct HD image stream requires active session or token. Profile link is available above."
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
                desc = (web_info or {}).get("description", "")
                md = (
                    f"### 📝 Post Captions Intelligence: `@{username}`\n\n"
                    f"**Public Snippet Analysis:**\n> {desc or 'No public timeline captions available.'}\n\n"
                    f"*(Deep timeline captions extraction requires active operator session or HikerAPI credits)*"
                )
                return {"command": "captions", "status": "partial", "markdown": md}

        # 4. HASHTAGS command
        elif cmd == "hashtags":
            found_tags = set()
            if web_info:
                text = (web_info.get("description") or "") + " " + (web_info.get("title") or "")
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
                    f"💡 *Hashtags indicate target's interests, industry, and geographic clusters.*"
                )
            else:
                md = (
                    f"### 🏷️ Hashtags Analysis: `@{username}`\n\n"
                    f"No explicit hashtags detected in public profile bio or meta tags.\n"
                )
            return {"command": "hashtags", "status": "success", "markdown": md, "hashtags": list(found_tags)}

        # 5. PHOTOS command
        elif cmd == "photos":
            md = (
                f"### 📸 Public Media & Gallery: `@{username}`\n\n"
                f"- **Profile Gallery:** [View on Instagram](https://www.instagram.com/{username}/)\n"
                f"- **Web Viewer Archive:** [Bibliogram / Picuki Mirror](https://www.picuki.com/profile/{username})\n\n"
                f"*(Automated batch image download is saved to `tools/osintgram/output/` when run via CLI)*"
            )
            return {"command": "photos", "status": "success", "markdown": md}

        return {
            "command": command,
            "status": "unknown_command",
            "markdown": f"⚠️ Unknown command `{command}`. Available commands: `info`, `propic`, `captions`, `hashtags`, `photos`, `exit`.",
        }
