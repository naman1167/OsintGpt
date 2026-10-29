"""
Platform Taxonomy, Category Clusters & Brand Accents.

Reverse-engineered from osintsearch.org and aligned with Osint_Gpt toolchain.
Maps 100+ public platforms into 12 structured taxonomies with brand accent colors,
labels, category groupings, and probe configuration.
"""

from __future__ import annotations

import re
from typing import Any

from app.schemas import PlatformCategory

# ── 12 Taxonomy Domain Definitions with Theme Accents ────────────────────────

PLATFORM_CATEGORIES: dict[str, dict[str, Any]] = {
    PlatformCategory.MAJOR_SOCIAL.value: {
        "label": "Major Social",
        "description": "Primary social identity networks with high-volume user registries",
        "accent": "#0084FF",
        "icon": "share-2",
    },
    PlatformCategory.SOCIAL_IDENTITY.value: {
        "label": "Social & Identity",
        "description": "Anonymous messaging, community chat, and alternative identity networks",
        "accent": "#EC1187",
        "icon": "user-check",
    },
    PlatformCategory.TECH_DEV.value: {
        "label": "Developer & Tech",
        "description": "Code repositories, developer communities, and security testing platforms",
        "accent": "#F26207",
        "icon": "code",
    },
    PlatformCategory.GAMING.value: {
        "label": "Gaming & Virtual",
        "description": "Gaming profiles, modding forums, competitive stats, and game servers",
        "accent": "#62B47A",
        "icon": "gamepad-2",
    },
    PlatformCategory.WRITING_READING.value: {
        "label": "Media & Knowledge",
        "description": "Wikis, blogging systems, movie databases, and publishing hubs",
        "accent": "#339966",
        "icon": "book-open",
    },
    PlatformCategory.CREATIVE_ART.value: {
        "label": "Design & Visual Art",
        "description": "Image hosting, 3D assets, generative models, and creative portfolios",
        "accent": "#FF3C85",
        "icon": "image",
    },
    PlatformCategory.MUSIC_AUDIO.value: {
        "label": "Audio & Podcasts",
        "description": "Audio streaming, beat production, music marketplaces, and radio stations",
        "accent": "#FFA200",
        "icon": "headphones",
    },
    PlatformCategory.COMMERCE_FINANCE.value: {
        "label": "Commerce & Trading",
        "description": "Investment networks, luxury resale, and marketplace forums",
        "accent": "#13C636",
        "icon": "dollar-sign",
    },
    PlatformCategory.DESIGN_MODDING.value: {
        "label": "Modding & Assets",
        "description": "Game modifications, website themes, digital templates, and design assets",
        "accent": "#DA8E35",
        "icon": "layers",
    },
    PlatformCategory.VIDEO_STREAMING.value: {
        "label": "Video & Live Streaming",
        "description": "Live streaming alerts, broadcast platforms, and video creator utilities",
        "accent": "#5A5AE6",
        "icon": "video",
    },
    PlatformCategory.WEB3_CRYPTO.value: {
        "label": "Web3 & Crypto",
        "description": "Decentralized social, blockchain voting, and crypto prediction markets",
        "accent": "#2E5CFF",
        "icon": "zap",
    },
    PlatformCategory.MISC.value: {
        "label": "Productivity & Lifestyle",
        "description": "Scheduling, fitness tracking, biodiversity logging, and outdoor activities",
        "accent": "#0072CE",
        "icon": "compass",
    },
}

# ── Complete Platform Catalog with Taxonomy & URLs ──────────────────────────

PLATFORMS_TAXONOMY: dict[str, dict[str, Any]] = {
    # Major Social
    "github": {
        "label": "GitHub",
        "category": PlatformCategory.TECH_DEV.value,
        "accent": "#24292e",
        "url_template": "https://github.com/{username}",
        "check_type": "status_code",
    },
    "instagram": {
        "label": "Instagram",
        "category": PlatformCategory.MAJOR_SOCIAL.value,
        "accent": "#E4405F",
        "url_template": "https://www.instagram.com/{username}/",
        "check_type": "status_code",
    },
    "x_twitter": {
        "label": "X (Twitter)",
        "category": PlatformCategory.MAJOR_SOCIAL.value,
        "accent": "#000000",
        "url_template": "https://x.com/{username}",
        "check_type": "status_code",
    },
    "reddit": {
        "label": "Reddit",
        "category": PlatformCategory.MAJOR_SOCIAL.value,
        "accent": "#FF4500",
        "url_template": "https://www.reddit.com/user/{username}",
        "check_type": "status_code",
    },
    "tiktok": {
        "label": "TikTok",
        "category": PlatformCategory.MAJOR_SOCIAL.value,
        "accent": "#000000",
        "url_template": "https://www.tiktok.com/@{username}",
        "check_type": "status_code",
    },
    "linkedin": {
        "label": "LinkedIn",
        "category": PlatformCategory.MAJOR_SOCIAL.value,
        "accent": "#0A66C2",
        "url_template": "https://www.linkedin.com/in/{username}",
        "check_type": "status_code",
    },
    "pinterest": {
        "label": "Pinterest",
        "category": PlatformCategory.MAJOR_SOCIAL.value,
        "accent": "#BD081C",
        "url_template": "https://www.pinterest.com/{username}/",
        "check_type": "status_code",
    },
    "youtube": {
        "label": "YouTube",
        "category": PlatformCategory.MAJOR_SOCIAL.value,
        "accent": "#FF0000",
        "url_template": "https://www.youtube.com/@{username}",
        "check_type": "status_code",
    },
    "telegram": {
        "label": "Telegram",
        "category": PlatformCategory.MAJOR_SOCIAL.value,
        "accent": "#229ED9",
        "url_template": "https://t.me/{username}",
        "check_type": "status_code",
    },
    "snapchat": {
        "label": "Snapchat",
        "category": PlatformCategory.MAJOR_SOCIAL.value,
        "accent": "#FFFC00",
        "url_template": "https://www.snapchat.com/add/{username}",
        "check_type": "status_code",
    },
    "mastodon": {
        "label": "Mastodon",
        "category": PlatformCategory.MAJOR_SOCIAL.value,
        "accent": "#6364FF",
        "url_template": "https://mastodon.social/@{username}",
        "check_type": "status_code",
    },
    "tumblr": {
        "label": "Tumblr",
        "category": PlatformCategory.MAJOR_SOCIAL.value,
        "accent": "#36465D",
        "url_template": "https://{username}.tumblr.com",
        "check_type": "status_code",
    },
    "pikabu": {
        "label": "Pikabu",
        "category": PlatformCategory.MAJOR_SOCIAL.value,
        "accent": "#8AC858",
        "url_template": "https://pikabu.ru/@{username}",
        "check_type": "status_code",
    },
    "kaskus": {
        "label": "Kaskus",
        "category": PlatformCategory.MAJOR_SOCIAL.value,
        "accent": "#1998ED",
        "url_template": "https://www.kaskus.co.id/@{username}",
        "check_type": "status_code",
    },
    # Gaming
    "minecraft": {
        "label": "Minecraft",
        "category": PlatformCategory.GAMING.value,
        "accent": "#62B47A",
        "url_template": "https://namemc.com/profile/{username}",
        "check_type": "status_code",
    },
    "haloinfinite": {
        "label": "Halo Infinite",
        "category": PlatformCategory.GAMING.value,
        "accent": "#1E7B3C",
        "url_template": "https://halotracker.com/halo-infinite/profile/xbl/{username}/overview",
        "check_type": "status_code",
    },
    "pokemon_showdown": {
        "label": "Pokémon Showdown",
        "category": PlatformCategory.GAMING.value,
        "accent": "#E3350D",
        "url_template": "https://pokemonshowdown.com/users/{username}",
        "check_type": "status_code",
    },
    "fivem_forum": {
        "label": "FiveM Forum",
        "category": PlatformCategory.GAMING.value,
        "accent": "#F40552",
        "url_template": "https://forum.cfx.re/u/{username}",
        "check_type": "status_code",
    },
    "rsi": {
        "label": "Roberts Space Industries",
        "category": PlatformCategory.GAMING.value,
        "accent": "#1C9DDB",
        "url_template": "https://robertsspaceindustries.com/citizens/{username}",
        "check_type": "status_code",
    },
    "nitrotype": {
        "label": "Nitro Type",
        "category": PlatformCategory.GAMING.value,
        "accent": "#D62F3A",
        "url_template": "https://www.nitrotype.com/racer/{username}",
        "check_type": "status_code",
    },
    "gaia_online": {
        "label": "Gaia Online",
        "category": PlatformCategory.GAMING.value,
        "accent": "#6A8FC7",
        "url_template": "https://www.gaiaonline.com/profiles/{username}",
        "check_type": "status_code",
    },
    "gamejolt": {
        "label": "Game Jolt",
        "category": PlatformCategory.GAMING.value,
        "accent": "#CCFF00",
        "url_template": "https://gamejolt.com/@{username}",
        "check_type": "status_code",
    },
    "habbocom": {
        "label": "Habbo",
        "category": PlatformCategory.GAMING.value,
        "accent": "#F6A800",
        "url_template": "https://www.habbo.com/profile/{username}",
        "check_type": "status_code",
    },
    "monkeytype": {
        "label": "Monkeytype",
        "category": PlatformCategory.GAMING.value,
        "accent": "#E2B714",
        "url_template": "https://monkeytype.com/profile/{username}",
        "check_type": "status_code",
    },
    "tetrio": {
        "label": "TETR.IO",
        "category": PlatformCategory.GAMING.value,
        "accent": "#9C4DFF",
        "url_template": "https://ch.tetr.io/u/{username}",
        "check_type": "status_code",
    },
    "twitch": {
        "label": "Twitch",
        "category": PlatformCategory.VIDEO_STREAMING.value,
        "accent": "#9146FF",
        "url_template": "https://www.twitch.tv/{username}",
        "check_type": "status_code",
    },
    # Tech & Dev
    "replit": {
        "label": "Replit",
        "category": PlatformCategory.TECH_DEV.value,
        "accent": "#F26207",
        "url_template": "https://replit.com/@{username}",
        "check_type": "status_code",
    },
    "pastebin": {
        "label": "Pastebin",
        "category": PlatformCategory.TECH_DEV.value,
        "accent": "#02456C",
        "url_template": "https://pastebin.com/u/{username}",
        "check_type": "status_code",
    },
    "virustotal": {
        "label": "VirusTotal",
        "category": PlatformCategory.TECH_DEV.value,
        "accent": "#394EFF",
        "url_template": "https://www.virustotal.com/gui/user/{username}",
        "check_type": "status_code",
    },
    "codecademy": {
        "label": "Codecademy",
        "category": PlatformCategory.TECH_DEV.value,
        "accent": "#3A10E5",
        "url_template": "https://www.codecademy.com/profiles/{username}",
        "check_type": "status_code",
    },
    "ifttt": {
        "label": "IFTTT",
        "category": PlatformCategory.TECH_DEV.value,
        "accent": "#8a8a8a",
        "url_template": "https://ifttt.com/p/{username}",
        "check_type": "status_code",
    },
    "topcoder": {
        "label": "Topcoder",
        "category": PlatformCategory.TECH_DEV.value,
        "accent": "#0AB88A",
        "url_template": "https://www.topcoder.com/members/{username}",
        "check_type": "status_code",
    },
    "codecanyon": {
        "label": "CodeCanyon",
        "category": PlatformCategory.TECH_DEV.value,
        "accent": "#82B541",
        "url_template": "https://codecanyon.net/user/{username}",
        "check_type": "status_code",
    },
    "codesnippetwiki": {
        "label": "Code Snippet Wiki",
        "category": PlatformCategory.TECH_DEV.value,
        "accent": "#8a8a8a",
        "url_template": "https://wiki.codesnippet.info/user/{username}",
        "check_type": "status_code",
    },
    # Web3 & Crypto
    "fragment": {
        "label": "Fragment",
        "category": PlatformCategory.WEB3_CRYPTO.value,
        "accent": "#2AABEE",
        "url_template": "https://fragment.com/username/{username}",
        "check_type": "status_code",
    },
    "polymarket": {
        "label": "Polymarket",
        "category": PlatformCategory.WEB3_CRYPTO.value,
        "accent": "#2E5CFF",
        "url_template": "https://polymarket.com/@{username}",
        "check_type": "status_code",
    },
    "hive": {
        "label": "Hive",
        "category": PlatformCategory.WEB3_CRYPTO.value,
        "accent": "#E31337",
        "url_template": "https://hive.blog/@{username}",
        "check_type": "status_code",
    },
    # Creative Art
    "picsart": {
        "label": "Picsart",
        "category": PlatformCategory.CREATIVE_ART.value,
        "accent": "#FF3C85",
        "url_template": "https://picsart.com/u/{username}",
        "check_type": "status_code",
    },
    "imgur": {
        "label": "Imgur",
        "category": PlatformCategory.CREATIVE_ART.value,
        "accent": "#1BB76E",
        "url_template": "https://imgur.com/user/{username}",
        "check_type": "status_code",
    },
    "imageshack": {
        "label": "ImageShack",
        "category": PlatformCategory.CREATIVE_ART.value,
        "accent": "#2D8FD5",
        "url_template": "https://imageshack.com/user/{username}",
        "check_type": "status_code",
    },
    "civitai": {
        "label": "Civitai",
        "category": PlatformCategory.CREATIVE_ART.value,
        "accent": "#228BE6",
        "url_template": "https://civitai.com/user/{username}",
        "check_type": "status_code",
    },
    # Music & Audio
    "audiojungle": {
        "label": "AudioJungle",
        "category": PlatformCategory.MUSIC_AUDIO.value,
        "accent": "#82B541",
        "url_template": "https://audiojungle.net/user/{username}",
        "check_type": "status_code",
    },
    "suno": {
        "label": "Suno",
        "category": PlatformCategory.MUSIC_AUDIO.value,
        "accent": "#FFFFFF",
        "url_template": "https://suno.com/@{username}",
        "check_type": "status_code",
    },
    "discogs": {
        "label": "Discogs",
        "category": PlatformCategory.MUSIC_AUDIO.value,
        "accent": "#8a8a8a",
        "url_template": "https://www.discogs.com/user/{username}",
        "check_type": "status_code",
    },
    "bandlab": {
        "label": "BandLab",
        "category": PlatformCategory.MUSIC_AUDIO.value,
        "accent": "#F12C18",
        "url_template": "https://www.bandlab.com/{username}",
        "check_type": "status_code",
    },
    "audiomack": {
        "label": "Audiomack",
        "category": PlatformCategory.MUSIC_AUDIO.value,
        "accent": "#FFA200",
        "url_template": "https://audiomack.com/{username}",
        "check_type": "status_code",
    },
    "mixlr": {
        "label": "Mixlr",
        "category": PlatformCategory.MUSIC_AUDIO.value,
        "accent": "#FF5A5F",
        "url_template": "https://mixlr.com/{username}",
        "check_type": "status_code",
    },
    # Writing & Reading
    "metawikiwikimedia": {
        "label": "Wikimedia Meta-Wiki",
        "category": PlatformCategory.WRITING_READING.value,
        "accent": "#339966",
        "url_template": "https://meta.wikimedia.org/wiki/User:{username}",
        "check_type": "status_code",
    },
    "archiveorg": {
        "label": "Archive.org",
        "category": PlatformCategory.WRITING_READING.value,
        "accent": "#8a8a8a",
        "url_template": "https://archive.org/details/@{username}",
        "check_type": "status_code",
    },
    "memrise": {
        "label": "Memrise",
        "category": PlatformCategory.WRITING_READING.value,
        "accent": "#FFBE0B",
        "url_template": "https://app.memrise.com/user/{username}/",
        "check_type": "status_code",
    },
    "wordpressorg": {
        "label": "WordPress.org",
        "category": PlatformCategory.WRITING_READING.value,
        "accent": "#21759B",
        "url_template": "https://profiles.wordpress.org/{username}/",
        "check_type": "status_code",
    },
    "tmdb": {
        "label": "TMDB",
        "category": PlatformCategory.WRITING_READING.value,
        "accent": "#01B4E4",
        "url_template": "https://www.themoviedb.org/u/{username}",
        "check_type": "status_code",
    },
    "wordpress": {
        "label": "WordPress",
        "category": PlatformCategory.WRITING_READING.value,
        "accent": "#21759B",
        "url_template": "https://{username}.wordpress.com",
        "check_type": "status_code",
    },
    "metacritic": {
        "label": "Metacritic",
        "category": PlatformCategory.WRITING_READING.value,
        "accent": "#FFCC34",
        "url_template": "https://www.metacritic.com/user/{username}",
        "check_type": "status_code",
    },
    "ao3": {
        "label": "Archive of Our Own",
        "category": PlatformCategory.WRITING_READING.value,
        "accent": "#990000",
        "url_template": "https://archiveofourown.org/users/{username}",
        "check_type": "status_code",
    },
    "zotero": {
        "label": "Zotero",
        "category": PlatformCategory.WRITING_READING.value,
        "accent": "#CC2936",
        "url_template": "https://www.zotero.org/{username}",
        "check_type": "status_code",
    },
    "buzzfeed": {
        "label": "BuzzFeed",
        "category": PlatformCategory.WRITING_READING.value,
        "accent": "#EE3322",
        "url_template": "https://www.buzzfeed.com/{username}",
        "check_type": "status_code",
    },
    # Design & Modding
    "nexusmods": {
        "label": "Nexus Mods",
        "category": PlatformCategory.DESIGN_MODDING.value,
        "accent": "#DA8E35",
        "url_template": "https://www.nexusmods.com/users/{username}",
        "check_type": "status_code",
    },
    "themeforest": {
        "label": "ThemeForest",
        "category": PlatformCategory.DESIGN_MODDING.value,
        "accent": "#82B541",
        "url_template": "https://themeforest.net/user/{username}",
        "check_type": "status_code",
    },
    "creativemarket": {
        "label": "Creative Market",
        "category": PlatformCategory.DESIGN_MODDING.value,
        "accent": "#1EB346",
        "url_template": "https://creativemarket.com/users/{username}",
        "check_type": "status_code",
    },
    # Commerce & Finance
    "etoro": {
        "label": "eToro",
        "category": PlatformCategory.COMMERCE_FINANCE.value,
        "accent": "#13C636",
        "url_template": "https://www.etoro.com/people/{username}",
        "check_type": "status_code",
    },
    "grailed": {
        "label": "Grailed",
        "category": PlatformCategory.COMMERCE_FINANCE.value,
        "accent": "#8a8a8a",
        "url_template": "https://www.grailed.com/{username}",
        "check_type": "status_code",
    },
    "warriorforum": {
        "label": "Warrior Forum",
        "category": PlatformCategory.COMMERCE_FINANCE.value,
        "accent": "#1E73BE",
        "url_template": "https://www.warriorforum.com/members/{username}.html",
        "check_type": "status_code",
    },
    # Social & Identity
    "matrix": {
        "label": "Matrix",
        "category": PlatformCategory.SOCIAL_IDENTITY.value,
        "accent": "#0DBD8B",
        "url_template": "https://matrix.to/#/@{username}:matrix.org",
        "check_type": "status_code",
    },
    "tellonym": {
        "label": "Tellonym",
        "category": PlatformCategory.SOCIAL_IDENTITY.value,
        "accent": "#FF3B5C",
        "url_template": "https://tellonym.me/{username}",
        "check_type": "status_code",
    },
    "ngl": {
        "label": "NGL",
        "category": PlatformCategory.SOCIAL_IDENTITY.value,
        "accent": "#EC1187",
        "url_template": "https://ngl.link/{username}",
        "check_type": "status_code",
    },
    "parler": {
        "label": "Parler",
        "category": PlatformCategory.SOCIAL_IDENTITY.value,
        "accent": "#BE1F2E",
        "url_template": "https://parler.com/{username}",
        "check_type": "status_code",
    },
    # Video & Streaming
    "periscope": {
        "label": "Periscope",
        "category": PlatformCategory.VIDEO_STREAMING.value,
        "accent": "#40A4C4",
        "url_template": "https://www.pscp.tv/{username}",
        "check_type": "status_code",
    },
    "donationalerts": {
        "label": "DonationAlerts",
        "category": PlatformCategory.VIDEO_STREAMING.value,
        "accent": "#F57507",
        "url_template": "https://www.donationalerts.com/r/{username}",
        "check_type": "status_code",
    },
    "streamelements": {
        "label": "StreamElements",
        "category": PlatformCategory.VIDEO_STREAMING.value,
        "accent": "#5A5AE6",
        "url_template": "https://streamelements.com/{username}",
        "check_type": "status_code",
    },
    # Misc & Lifestyle
    "geocaching": {
        "label": "Geocaching",
        "category": PlatformCategory.MISC.value,
        "accent": "#02874D",
        "url_template": "https://www.geocaching.com/p/default.aspx?u={username}",
        "check_type": "status_code",
    },
    "myfitnesspal": {
        "label": "MyFitnessPal",
        "category": PlatformCategory.MISC.value,
        "accent": "#0072CE",
        "url_template": "https://www.myfitnesspal.com/profile/{username}",
        "check_type": "status_code",
    },
    "hevy": {
        "label": "Hevy",
        "category": PlatformCategory.MISC.value,
        "accent": "#1E88E5",
        "url_template": "https://hevy.com/user/{username}",
        "check_type": "status_code",
    },
    "wanderlog": {
        "label": "Wanderlog",
        "category": PlatformCategory.MISC.value,
        "accent": "#F76B4D",
        "url_template": "https://wanderlog.com/@{username}",
        "check_type": "status_code",
    },
    "inaturalist": {
        "label": "iNaturalist",
        "category": PlatformCategory.MISC.value,
        "accent": "#74AC00",
        "url_template": "https://www.inaturalist.org/people/{username}",
        "check_type": "status_code",
    },
    "calendly": {
        "label": "Calendly",
        "category": PlatformCategory.MISC.value,
        "accent": "#006BFF",
        "url_template": "https://calendly.com/{username}",
        "check_type": "status_code",
    },
    "weebly": {
        "label": "Weebly",
        "category": PlatformCategory.MISC.value,
        "accent": "#2990EA",
        "url_template": "https://{username}.weebly.com",
        "check_type": "status_code",
    },
}


# ── Selector Classification & Normalization ─────────────────────────────────

_EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
_PHONE_REGEX = re.compile(r"^(\+?\d{1,4}?[-.\s]?)?(\(?\d{3}\)?[-.\s]?)?[\d\s\-]{6,12}$")


def classify_selector(query: str) -> str:
    """Classify input string as 'email', 'phone', or 'username'."""
    q = query.strip()
    if _EMAIL_REGEX.match(q):
        return "email"
    # Digits with optional +, -, spaces, parentheses (at least 7 digits)
    digits = re.sub(r"\D", "", q)
    if len(digits) >= 7 and _PHONE_REGEX.match(q):
        return "phone"
    return "username"


def normalize_selector(query: str, mode: str) -> str:
    """Normalize input value according to selector mode."""
    q = query.strip()
    if mode == "email":
        return q.lower()
    if mode == "phone":
        digits = re.sub(r"\D", "", q)
        if q.startswith("+"):
            return f"+{digits}"
        return digits
    # Username: strip leading @ and whitespace
    return q.lstrip("@").strip()


def get_platform(platform_id: str) -> dict[str, Any] | None:
    """Lookup platform metadata by id slug."""
    return PLATFORMS_TAXONOMY.get(platform_id.lower())


def get_platforms_by_category(category: str) -> list[dict[str, Any]]:
    """Retrieve all platforms assigned to a given category."""
    cat = category.lower()
    return [
        {"id": k, **v}
        for k, v in PLATFORMS_TAXONOMY.items()
        if v.get("category", "").lower() == cat
    ]
