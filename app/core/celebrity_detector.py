"""
Celebrity & Influencer Detector for Instagram Social Graph Intelligence.

Given a list of Instagram accounts that a target follows, this module:
1. Classifies each account by tier (mega_celebrity, celebrity, macro_influencer,
   micro_influencer, brand, public_figure, regular).
2. Uses follower-count thresholds as the primary signal (no login required).
3. Optionally cross-references a curated list of well-known verified handles.
4. Returns a structured summary suitable for the Gemini agentic pipeline.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

# ─── Tier thresholds (follower count) ────────────────────────────────────────
_TIERS: list[tuple[int, str, str]] = [
    (10_000_000, "mega_celebrity",    "🌟 Mega Celebrity"),
    (1_000_000,  "celebrity",         "⭐ Celebrity"),
    (500_000,    "macro_influencer",  "🎯 Macro Influencer"),
    (100_000,    "public_figure",     "🏅 Public Figure / Creator"),
    (10_000,     "micro_influencer",  "📣 Micro Influencer"),
    (0,          "regular",           "👤 Regular Account"),
]

# Well-known celebrity handles that we recognise even without follower count
_KNOWN_CELEBRITY_HANDLES: set[str] = {
    # Global music
    "taylorswift", "beyonce", "rihanna", "katy_perry", "arianagrande",
    "selenagomez", "justinbieber", "drake", "eminem", "shakira", "billieeilish",
    "theweeknd", "dualipa", "edsheeran", "postmalone", "brunomars", "coldplay",
    # Indian music
    "arijitsingh", "diljitdosanjh", "karanaujla_official", "badboyshah",
    "raftaarmusic", "shreyaghoshal", "sidhu_moosewala", "apdhillon", "anuvjain",
    "nehakakkar", "armaanmalik", "darshanravaldz", "prateekkuhad", "sunidhichauhan5",
    # Bollywood / Indian entertainment
    "amitabhbachchan", "srbachchan", "iamsrk", "akshaykumar", "beingsalmankhan",
    "deepikapadukone", "katrinakaif", "priyankachopra", "aliaabhatt", "alia.bhatt.fc",
    "ranveersingh", "hrithikroshan", "shraddhakapoor", "kiaraaliaadvani",
    "kritisanon", "kartikaaryan", "vickykaushal09", "ranbirkapoor", "varundvn",
    "sidmalhotra", "ananyapanday", "saraalikhan95", "janhvikapoor", "shahidkapoor",
    # Global sports
    "cristiano", "leomessi10", "neymarjr", "kingjames", "kmbappe", "erling.haaland",
    "rogerfederer", "rafaelnadal", "usainbolt", "serenawilliams", "stephencurry30",
    "lewishamilton", "maxverstappen1", "conormcgregor", "khabib_nurmagomedov",
    # Indian sports / Cricket
    "virat.kohli", "rohitsharma45", "sachintendulkar", "mahi7781", "hardikpandya93",
    "klrahul", "shubmangill", "jaspritb1", "rishabpant", "ravindra.jadeja",
    "shreyas41", "suryakumar_14", "smriti_mandhana", "neeraj____chopra",
    # Tech / Business / Startups
    "elonmusk", "jeffbezos", "satyanadella", "samaltman", "zuck", "sundarpichai",
    "billgates", "naval", "nithinkamath", "kunalb11", "warrenbuffet",
    "anupamkher", "ashneer.grover", "aman_gupta_boat", "namitathapar", "peyushbansal",
    # Fitness / Bodybuilding
    "cbum", "schwarzenegger", "ronniecoleman8", "athleanx", "davidgoggins",
    "jeff_seid", "tarungillfitness", "guru_mann", "yatindersingh_official",
    "fitmuscletv", "jeetselal", "abhishekyadavfitness", "mukeshgahlotfitness",
    # Entertainment / Hollywood
    "therock", "vindiesel", "willsmith", "leonardodicaprio", "tomcruise",
    "robertdowneyjr", "chrishemsworth", "chrisevans", "zendaya", "tomholland2013",
    # Indian influencers / YouTubers / Creators
    "bhuvan.bam22", "carryminati", "ashishchanchlani", "technicalguruji",
    "techburner", "geekyranjitofficial", "tanmaybhat", "warikoo", "sharanhegde",
    "flyingbeast320", "mostlysane", "beerbiceps", "ranveerallahbadia", "dhruvrathee",
    # Pages / Curated Communities / Media
    "instagram", "natgeo", "natgeotravel", "nasa", "bbcnews", "cnn", "nytimes",
    "forbes", "bloomberg", "theverge", "techcrunch", "wired", "beautifuldestinations",
}

# Known brand handles
_KNOWN_BRAND_HANDLES: set[str] = {
    # Sportswear & Athleisure
    "nike", "adidas", "puma", "underarmour", "reebok", "gymshark", "lululemon",
    "asics", "newbalance", "myproteinin", "muscleblaze",
    # Tech & Electronics
    "apple", "google", "microsoft", "amazon", "samsung", "sony", "oneplus",
    "boat.nirvana", "nvidia", "intel", "amd", "playstation", "xbox",
    # Luxury & Fashion
    "zara", "hm", "gucci", "louisvuitton", "dior", "prada", "balenciaga",
    "versace", "rolex", "tagheuer", "levis", "calvinklein", "tommyhilfiger",
    "nykaa", "myntra", "flipkart", "zudio",
    # Automotive
    "ferrari", "lamborghini", "porsche", "bmw", "mercedesbenz", "audi",
    "rollsroycecars", "bugatti", "mclaren", "royalenfield", "ktm_india",
    # Media & Entertainment
    "netflix", "spotify", "redbull", "cocacola", "pepsi", "marvel", "dc",
}

# Direct mapping of prominent accounts to primary interest categories
_HANDLE_CATEGORY_MAP: dict[str, str] = {
    # Fitness
    "cbum": "💪 Fitness / Health",
    "schwarzenegger": "💪 Fitness / Health",
    "ronniecoleman8": "💪 Fitness / Health",
    "athleanx": "💪 Fitness / Health",
    "davidgoggins": "💪 Fitness / Health",
    "jeff_seid": "💪 Fitness / Health",
    "tarungillfitness": "💪 Fitness / Health",
    "guru_mann": "💪 Fitness / Health",
    "yatindersingh_official": "💪 Fitness / Health",
    "fitmuscletv": "💪 Fitness / Health",
    "jeetselal": "💪 Fitness / Health",
    "gymshark": "💪 Fitness / Health",
    "myproteinin": "💪 Fitness / Health",
    "muscleblaze": "💪 Fitness / Health",
    # Tech & AI
    "samaltman": "💻 Tech / Gaming",
    "zuck": "💻 Tech / Gaming",
    "elonmusk": "💻 Tech / Gaming",
    "satyanadella": "💻 Tech / Gaming",
    "sundarpichai": "💻 Tech / Gaming",
    "billgates": "💻 Tech / Gaming",
    "technicalguruji": "💻 Tech / Gaming",
    "techburner": "💻 Tech / Gaming",
    "geekyranjitofficial": "💻 Tech / Gaming",
    "techcrunch": "💻 Tech / Gaming",
    "theverge": "💻 Tech / Gaming",
    "wired": "💻 Tech / Gaming",
    "nvidia": "💻 Tech / Gaming",
    "apple": "💻 Tech / Gaming",
    "google": "💻 Tech / Gaming",
    "microsoft": "💻 Tech / Gaming",
    # Sports & Cricket
    "virat.kohli": "🏏 Cricket / Sports",
    "rohitsharma45": "🏏 Cricket / Sports",
    "sachintendulkar": "🏏 Cricket / Sports",
    "mahi7781": "🏏 Cricket / Sports",
    "hardikpandya93": "🏏 Cricket / Sports",
    "klrahul": "🏏 Cricket / Sports",
    "shubmangill": "🏏 Cricket / Sports",
    "jaspritb1": "🏏 Cricket / Sports",
    "cristiano": "🏏 Cricket / Sports",
    "leomessi10": "🏏 Cricket / Sports",
    "neymarjr": "🏏 Cricket / Sports",
    "kmbappe": "🏏 Cricket / Sports",
    "erling.haaland": "🏏 Cricket / Sports",
    "kingjames": "🏏 Cricket / Sports",
    "stephencurry30": "🏏 Cricket / Sports",
    "lewishamilton": "🏎️ Automobiles / Racing",
    "maxverstappen1": "🏎️ Automobiles / Racing",
    # Entertainment / Bollywood
    "iamsrk": "🎬 Entertainment",
    "beingsalmankhan": "🎬 Entertainment",
    "amitabhbachchan": "🎬 Entertainment",
    "akshaykumar": "🎬 Entertainment",
    "deepikapadukone": "🎬 Entertainment",
    "katrinakaif": "🎬 Entertainment",
    "priyankachopra": "🎬 Entertainment",
    "aliaabhatt": "🎬 Entertainment",
    "ranveersingh": "🎬 Entertainment",
    "hrithikroshan": "🎬 Entertainment",
    "therock": "🎬 Entertainment",
    "netflix": "🎬 Entertainment",
    # Music
    "arijitsingh": "🎵 Music",
    "diljitdosanjh": "🎵 Music",
    "karanaujla_official": "🎵 Music",
    "badboyshah": "🎵 Music",
    "raftaarmusic": "🎵 Music",
    "sidhu_moosewala": "🎵 Music",
    "apdhillon": "🎵 Music",
    "anuvjain": "🎵 Music",
    "taylorswift": "🎵 Music",
    "arianagrande": "🎵 Music",
    "drake": "🎵 Music",
    "eminem": "🎵 Music",
    "spotify": "🎵 Music",
    # Automobiles
    "ferrari": "🏎️ Automobiles / Racing",
    "lamborghini": "🏎️ Automobiles / Racing",
    "porsche": "🏎️ Automobiles / Racing",
    "bmw": "🏎️ Automobiles / Racing",
    "mercedesbenz": "🏎️ Automobiles / Racing",
    "audi": "🏎️ Automobiles / Racing",
    "bugatti": "🏎️ Automobiles / Racing",
    "rollsroycecars": "🏎️ Automobiles / Racing",
    # Finance / Business / Investing
    "warrenbuffet": "💰 Finance / Crypto",
    "naval": "💰 Finance / Crypto",
    "nithinkamath": "💰 Finance / Crypto",
    "kunalb11": "💰 Finance / Crypto",
    "ashneer.grover": "💰 Finance / Crypto",
    "warikoo": "💰 Finance / Crypto",
    "sharanhegde": "💰 Finance / Crypto",
    # Travel
    "natgeo": "✈️ Travel / Adventure",
    "natgeotravel": "✈️ Travel / Adventure",
    "beautifuldestinations": "✈️ Travel / Adventure",
    "nasa": "✈️ Travel / Adventure",
    # Fashion & Luxury
    "zara": "👗 Fashion / Lifestyle",
    "hm": "👗 Fashion / Lifestyle",
    "gucci": "👗 Fashion / Lifestyle",
    "louisvuitton": "👗 Fashion / Lifestyle",
    "dior": "👗 Fashion / Lifestyle",
    "prada": "👗 Fashion / Lifestyle",
    "rolex": "👗 Fashion / Lifestyle",
    "nike": "👗 Fashion / Lifestyle",
    "adidas": "👗 Fashion / Lifestyle",
    "puma": "👗 Fashion / Lifestyle",
}


def _classify_account(
    username: str,
    follower_count: int | None,
    is_verified: bool = False,
) -> dict[str, str]:
    """Returns a tier classification dict for a single account."""
    uname = username.strip().lower().lstrip("@")

    # Brand override
    if uname in _KNOWN_BRAND_HANDLES:
        return {"tier": "brand", "label": "🏢 Brand / Organisation", "username": uname}

    # Known celebrity override (even if follower_count unavailable)
    if uname in _KNOWN_CELEBRITY_HANDLES:
        tier = "celebrity"
        label = "⭐ Celebrity"
        if follower_count and follower_count >= 10_000_000:
            tier, label = "mega_celebrity", "🌟 Mega Celebrity"
        return {"tier": tier, "label": label, "username": uname}

    # Verified badge → at least public_figure
    if is_verified and (follower_count is None or follower_count < 500_000):
        return {"tier": "public_figure", "label": "🏅 Public Figure (Verified)", "username": uname}

    # Follower-count thresholds
    if follower_count is not None:
        for threshold, tier, label in _TIERS:
            if follower_count >= threshold:
                return {"tier": tier, "label": label, "username": uname}

    return {"tier": "regular", "label": "👤 Regular Account", "username": uname}


def classify_following_list(
    following: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Classifies a list of accounts the target follows.

    Args:
        following: List of account dicts. Each dict may contain:
                   - username (str)
                   - follower_count (int | None)
                   - is_verified (bool)
                   - full_name (str | None)

    Returns:
        {
            "total": int,
            "celebrities": [...],       # tier in (mega_celebrity, celebrity, macro_influencer)
            "brands": [...],
            "public_figures": [...],
            "micro_influencers": [...],
            "regular": [...],
            "summary_md": str,          # human-readable markdown summary
        }
    """
    buckets: dict[str, list[dict[str, Any]]] = {
        "mega_celebrity": [],
        "celebrity": [],
        "macro_influencer": [],
        "public_figure": [],
        "brand": [],
        "micro_influencer": [],
        "regular": [],
    }

    category_counts: dict[str, int] = {}

    for acct in following:
        uname = str(acct.get("username", "")).strip().lstrip("@")
        if not uname:
            continue
        fc = acct.get("follower_count")
        try:
            fc = int(fc) if fc is not None else None
        except (TypeError, ValueError):
            fc = None
        is_v = bool(acct.get("is_verified", False))
        fn = acct.get("full_name", "")

        # Category mapping from handle or keywords
        cat = _HANDLE_CATEGORY_MAP.get(uname.lower())
        if not cat:
            low_text = f"{uname.lower()} {fn.lower()}"
            if any(k in low_text for k in ("gym", "fit", "workout", "muscle", "bodybuild", "trainer")):
                cat = "💪 Fitness / Health"
            elif any(k in low_text for k in ("tech", "code", "dev", "ai", "software", "crypto", "data", "robot")):
                cat = "💻 Tech / Gaming"
            elif any(k in low_text for k in ("cricket", "fc", "football", "sport", "athlete")):
                cat = "🏏 Cricket / Sports"
            elif any(k in low_text for k in ("music", "singer", "dj", "records", "band", "audio")):
                cat = "🎵 Music"
            elif any(k in low_text for k in ("film", "actor", "cinema", "movie", "production")):
                cat = "🎬 Entertainment"
            elif any(k in low_text for k in ("auto", "cars", "motor", "racing", "speed", "garage")):
                cat = "🏎️ Automobiles / Racing"
            elif any(k in low_text for k in ("fashion", "style", "couture", "model", "jewel", "luxury")):
                cat = "👗 Fashion / Lifestyle"
            elif any(k in low_text for k in ("travel", "tour", "explore", "trips", "hotel", "resort")):
                cat = "✈️ Travel / Adventure"

        if cat:
            category_counts[cat] = category_counts.get(cat, 0) + 1

        result = _classify_account(uname, fc, is_v)
        tier = result["tier"]
        buckets.setdefault(tier, []).append(
            {
                "username": uname,
                "full_name": fn,
                "tier": tier,
                "label": result["label"],
                "category": cat,
                "follower_count": fc,
                "is_verified": is_v,
            }
        )

    celebrities = buckets["mega_celebrity"] + buckets["celebrity"] + buckets["macro_influencer"]
    public_figures = buckets["public_figure"]
    brands = buckets["brand"]
    micro = buckets["micro_influencer"]
    regular = buckets["regular"]

    # Build markdown summary
    lines = ["### 🌐 Social Graph Classification\n"]

    if category_counts:
        lines.append("**🎯 Following Interest Distribution:**")
        sorted_cats = sorted(category_counts.items(), key=lambda x: x[1], reverse=True)
        for cat_name, cnt in sorted_cats:
            lines.append(f"- **{cat_name}**: `{cnt}` accounts")
        lines.append("")

    if celebrities:
        lines.append(f"**🌟 Celebrity Connections ({len(celebrities)}):**")
        for c in celebrities[:20]:
            fc_str = f"{c['follower_count']:,}" if c["follower_count"] else "unknown"
            fn_part = f" ({c['full_name']})" if c.get("full_name") else ""
            cat_part = f" *[{c['category']}]*" if c.get("category") else ""
            lines.append(f"- {c['label']} `@{c['username']}`{fn_part}{cat_part} — Followers: {fc_str}")
        lines.append("")

    if brands:
        lines.append(f"**🏢 Brands & Organisations ({len(brands)}):**")
        for b in brands[:15]:
            fn_part = f" — {b['full_name']}" if b.get("full_name") else ""
            lines.append(f"- `@{b['username']}`{fn_part}")
        lines.append("")

    if public_figures:
        lines.append(f"**🏅 Public Figures / Verified ({len(public_figures)}):**")
        for p in public_figures[:10]:
            fn_part = f" — {p['full_name']}" if p.get("full_name") else ""
            lines.append(f"- `@{p['username']}`{fn_part}")
        lines.append("")

    if micro:
        lines.append(f"**📣 Micro Influencers ({len(micro)}):**")
        for m in micro[:10]:
            lines.append(f"- `@{m['username']}`")
        lines.append("")

    total = sum(len(v) for v in buckets.values())
    lines.append(f"\n*Total accounts analysed: **{total}***")

    return {
        "total": total,
        "celebrities": celebrities,
        "brands": brands,
        "public_figures": public_figures,
        "micro_influencers": micro,
        "regular": regular,
        "category_distribution": category_counts,
        "top_categories": [c[0] for c in sorted(category_counts.items(), key=lambda x: x[1], reverse=True)],
        "buckets": buckets,
        "summary_md": "\n".join(lines),
    }
