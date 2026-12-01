"""
Automated Headless Chromium (Playwright) Instagram Collector.

Executes all Instagram API & DOM collection *inside* a real Chromium browser
context with the user's sessionid cookie injected, guaranteeing authentic TLS/JA3
fingerprints, real cookies, human-paced jitter, and automatic circuit breaking.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any
from urllib.parse import unquote

from app.core.ig_rate_guard import ig_rate_guard
from app.core.security import get_effective_instagram_session

logger = logging.getLogger(__name__)

_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

_BROWSER_COLLECT_SCRIPT = r"""
async (cfg) => {
  const username = cfg.username;
  const result = {
    source: "osintgpt_playwright_stealth_collector",
    collected_at_utc: new Date().toISOString(),
    username: username,
    profile: {},
    following: [],
    followers: [],
    posts: [],
    tagged_posts: [],
    highlights: [],
    highlight_items: [],
    comments: [],
    circuit_breaker_triggered: false,
    circuit_breaker_reason: "",
  };

  function getCookie(name) {
    const m = document.cookie.match(new RegExp("(^| )" + name + "=([^;]+)"));
    return m ? decodeURIComponent(m[2]) : "";
  }

  function sleepJitter(minMs = 1200, maxMs = 2200) {
    const ms = Math.floor(Math.random() * (maxMs - minMs + 1)) + minMs;
    return new Promise((r) => setTimeout(r, ms));
  }

  function shortcodeToMediaId(shortcode) {
    if (!shortcode) return "";
    const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";
    let id = 0n;
    for (const ch of shortcode) {
      const idx = alphabet.indexOf(ch);
      if (idx < 0) return "";
      id = id * 64n + BigInt(idx);
    }
    return id.toString();
  }

  const csrfToken = getCookie("csrftoken");
  const igHeaders = {
    "X-IG-App-ID": "936619743392459",
    "X-ASBD-ID": "129477",
    "X-IG-WWW-Claim": "0",
    "X-Requested-With": "XMLHttpRequest",
    "Accept": "*/*",
  };
  if (csrfToken) igHeaders["X-CSRFToken"] = csrfToken;

  async function safeFetchJson(url, isCritical = false) {
    if (result.circuit_breaker_triggered) return null;
    try {
      const resp = await fetch(url, {
        method: "GET",
        headers: igHeaders,
        credentials: "include",
      });
      if (resp.status === 401) {
        result.circuit_breaker_triggered = true;
        result.circuit_breaker_reason = "HTTP 401 Session expired or unauthenticated";
        return null;
      }
      if (resp.status === 429 || resp.status === 403) {
        if (isCritical) {
          result.circuit_breaker_triggered = true;
          result.circuit_breaker_reason = `HTTP ${resp.status} rate signal on core endpoint`;
        }
        return null;
      }
      const txt = await resp.text();
      if (txt.includes("checkpoint_required") || txt.includes("challenge_required")) {
        result.circuit_breaker_triggered = true;
        result.circuit_breaker_reason = "Instagram checkpoint/challenge signal detected";
        return null;
      }
      try {
        return JSON.parse(txt);
      } catch (_) {
        return null;
      }
    } catch (_) {
      return null;
    }
  }

  // 1. Resolve Target Profile: Check DOM / meta first (fast & avoids 429 on deprecated endpoints)
  let userObj = null;
  const pageHtml = document.documentElement.innerHTML || "";
  let extractedPk = "";

  const mProfileId = pageHtml.match(/"profile_id":\s*"?(\d+)"?/);
  if (mProfileId && mProfileId[1]) extractedPk = mProfileId[1];
  if (!extractedPk) {
    const mUserId = pageHtml.match(/"user_id":\s*"?(\d+)"?/);
    if (mUserId && mUserId[1]) extractedPk = mUserId[1];
  }
  if (!extractedPk) {
    const mTargetId = pageHtml.match(/"target_id":\s*"?(\d+)"?/);
    if (mTargetId && mTargetId[1]) extractedPk = mTargetId[1];
  }
  if (!extractedPk && cfg.currentUserId) {
    if (pageHtml.toLowerCase().includes(username.toLowerCase()) || cfg.isCurrentUser) {
      extractedPk = String(cfg.currentUserId);
    }
  }

  let ogFollowers = 0, ogFollowing = 0, ogPosts = 0;
  const ogDesc = document.querySelector('meta[property="og:description"]')?.getAttribute("content") || "";
  const mCounts = ogDesc.match(/([\d,]+)\s+Followers?,\s*([\d,]+)\s+Following?,\s*([\d,]+)\s+Posts?/i);
  if (mCounts) {
    ogFollowers = parseInt(mCounts[1].replace(/,/g, ''), 10) || 0;
    ogFollowing = parseInt(mCounts[2].replace(/,/g, ''), 10) || 0;
    ogPosts = parseInt(mCounts[3].replace(/,/g, ''), 10) || 0;
  }
  const ogImage = document.querySelector('meta[property="og:image"]')?.getAttribute("content") || "";
  const ogTitle = document.querySelector('meta[property="og:title"]')?.getAttribute("content") || "";

  if (extractedPk) {
    userObj = {
      id: extractedPk,
      pk: extractedPk,
      username: username,
      full_name: ogTitle.replace(/•.*$/g, '').replace(/[\(\)@]/g, '').trim(),
      biography: "",
      follower_count: ogFollowers,
      following_count: ogFollowing,
      media_count: ogPosts,
      is_private: pageHtml.includes("This account is private"),
      is_verified: pageHtml.includes("Verified") || pageHtml.includes('is_verified":true'),
      profile_pic_url_hd: ogImage,
    };
  }

  if (!userObj && !result.circuit_breaker_triggered) {
    const wpJson = await safeFetchJson(
      `https://www.instagram.com/api/v1/users/web_profile_info/?username=${encodeURIComponent(username)}`,
      false
    );
    if (wpJson?.data?.user) {
      userObj = wpJson.data.user;
    }
  }

  if (!userObj && !result.circuit_breaker_triggered) {
    const searchJson = await safeFetchJson(
      `https://www.instagram.com/api/v1/web/search/topsearch/?query=${encodeURIComponent(username)}`,
      false
    );
    const matched = (searchJson?.users || []).find(
      (entry) => (entry?.user?.username || "").toLowerCase() === username.toLowerCase()
    )?.user;
    if (matched && (matched.pk || matched.id)) {
      userObj = {
        id: String(matched.pk || matched.id),
        username: matched.username || username,
        full_name: matched.full_name || "",
        is_private: Boolean(matched.is_private),
        is_verified: Boolean(matched.is_verified),
        profile_pic_url: matched.profile_pic_url || "",
      };
    }
  }

  const pk = String(userObj?.id || userObj?.pk || extractedPk || "");
  result.profile = {
    id: pk,
    username: userObj?.username || username,
    full_name: userObj?.full_name || ogTitle.replace(/•.*$/g, '').replace(/[\(\)@]/g, '').trim() || username,
    biography: userObj?.biography || "",
    external_url: userObj?.external_url || "",
    follower_count: userObj?.edge_followed_by?.count || userObj?.follower_count || ogFollowers,
    following_count: userObj?.edge_follow?.count || userObj?.following_count || ogFollowing,
    is_private: Boolean(userObj?.is_private),
    is_verified: Boolean(userObj?.is_verified),
    profile_pic_url_hd: userObj?.profile_pic_url_hd || userObj?.profile_pic_url || ogImage,
  };

  if (!pk && !result.circuit_breaker_triggered) {
    return result;
  }

  // 2. Following & Followers Pagination
  async function collectFriendships(kind, maxPages, destArr) {
    let nextMaxId = null;
    for (let page = 0; page < maxPages; page++) {
      if (result.circuit_breaker_triggered) break;
      await sleepJitter(900, 1600);
      const url = new URL(`https://www.instagram.com/api/v1/friendships/${pk}/${kind}/`);
      url.searchParams.set("count", "50");
      if (nextMaxId) url.searchParams.set("max_id", nextMaxId);
      const fJson = await safeFetchJson(url.toString(), false);
      const users = fJson?.users || [];
      for (const u of users) {
        destArr.push({
          pk: String(u.pk || u.id || ""),
          username: u.username || "",
          full_name: u.full_name || "",
          is_verified: Boolean(u.is_verified),
          is_private: Boolean(u.is_private),
        });
      }
      nextMaxId = fJson?.next_max_id;
      if (!nextMaxId || users.length === 0) break;
    }
  }

  if (!result.circuit_breaker_triggered && pk) {
    if (cfg.maxFollowingPages > 0) {
      await collectFriendships("following", cfg.maxFollowingPages, result.following);
    }
    if (!result.circuit_breaker_triggered && cfg.maxFollowersPages > 0) {
      await collectFriendships("followers", cfg.maxFollowersPages, result.followers);
    }
  }

  // 3. Published Posts
  if (!result.circuit_breaker_triggered && pk) {
    await sleepJitter(1000, 1600);
    const feedJson = await safeFetchJson(`https://www.instagram.com/api/v1/feed/user/${pk}/?count=18`);
    const feedItems = feedJson?.items || [];
    for (const fi of feedItems) {
      const code = fi.code || "";
      if (!code) continue;
      result.posts.push({
        pk: String(fi.pk || fi.id || shortcodeToMediaId(code)),
        code: code,
        post_url: `https://www.instagram.com/p/${code}/`,
        caption: fi.caption?.text || "",
        location: fi.location?.name || "",
        like_count: fi.like_count || 0,
        comment_count: fi.comment_count || 0,
        taken_at: fi.taken_at ? new Date(fi.taken_at * 1000).toISOString() : "",
        image_url: fi.image_versions2?.candidates?.[0]?.url || "",
        tagged_users: (fi.usertags?.in || []).map((t) => t.user?.username).filter(Boolean),
        is_video: Boolean(fi.media_type === 2),
      });
    }
  }

  // 4. Tagged Candid Posts
  if (!result.circuit_breaker_triggered && pk) {
    await sleepJitter(1000, 1600);
    const tagJson = await safeFetchJson(`https://www.instagram.com/api/v1/usertags/${pk}/feed/?count=24`);
    if (tagJson?.items && tagJson.items.length > 0) {
      result.tagged_posts = tagJson.items.slice(0, 24);
    }
  }

  // 5. Story Highlights & Frames
  if (!result.circuit_breaker_triggered && pk) {
    await sleepJitter(1000, 1500);
    const trayJson = await safeFetchJson(`https://www.instagram.com/api/v1/highlights/${pk}/highlights_tray/`);
    const trays = trayJson?.tray || [];
    result.highlights = trays.map((t) => ({
      id: String(t.id || ""),
      title: t.title || "Highlight",
      cover_url: t.cover_media?.cropped_image_version?.url || "",
      media_count: t.media_count || 0,
    }));

    const topTrays = trays.slice(0, cfg.maxHighlightTrays || 6);
    for (let i = 0; i < topTrays.length; i += 4) {
      if (result.circuit_breaker_triggered) break;
      const chunk = topTrays.slice(i, i + 4);
      const idsParam = chunk.map((t) => encodeURIComponent(t.id)).join("&reel_ids=");
      await sleepJitter(900, 1400);
      const reelJson = await safeFetchJson(`https://www.instagram.com/api/v1/feed/reels_media/?reel_ids=${idsParam}`);
      const reelsMap = reelJson?.reels || {};
      for (const [rid, rObj] of Object.entries(reelsMap)) {
        const cleanRid = rid.replace("highlight:", "");
        const matchedTray = trays.find((t) => String(t.id).replace("highlight:", "") === cleanRid);
        const hTitle = matchedTray?.title || "Highlight";
        for (const item of (rObj?.items || [])) {
          item.reel_id = cleanRid;
          item.highlight_title = hTitle;
          result.highlight_items.push(item);
        }
      }
    }
  }

  // 6. Comments & Threaded Replies (Own Posts + Tagged Posts + Mutual Friends)
  function recordComment(c, pInfo) {
    if (!c) return;
    const cAuthor = (c.user?.username || c.author || "").trim();
    const isTarget = cAuthor.toLowerCase() === username.toLowerCase();
    result.comments.push({
      text: c.text || "",
      author: cAuthor,
      author_full_name: c.user?.full_name || c.author_full_name || "",
      author_pic: c.user?.profile_pic_url || c.author_pic || "",
      is_target: isTarget,
      post_code: pInfo.code || "",
      post_author: pInfo.author || "",
      post_caption: pInfo.caption || "",
      post_image: pInfo.image || "",
      created_at: c.created_at || null,
    });
  }

  if (!result.circuit_breaker_triggered) {
    const postsToCheck = [];
    for (const p of result.posts) {
      postsToCheck.push({
        id: p.pk,
        code: p.code,
        author: username,
        caption: p.caption || "",
        image: p.image_url || "",
        comment_count: p.comment_count || 1,
      });
    }
    for (const tp of result.tagged_posts) {
      const tpCode = tp.code || "";
      if (!postsToCheck.some((pt) => pt.code === tpCode)) {
        postsToCheck.push({
          id: String(tp.pk || tp.id || shortcodeToMediaId(tpCode) || ""),
          code: tpCode,
          author: tp.user?.username || tp.author?.username || "friend",
          caption: tp.caption?.text || tp.caption || "",
          image: tp.image_versions2?.candidates?.[0]?.url || tp.image_url || "",
          comment_count: tp.comment_count || 1,
        });
      }
    }

    const capped = postsToCheck.filter((p) => p.comment_count > 0 && p.id).slice(0, cfg.maxCommentPosts || 12);
    for (const pInfo of capped) {
      if (result.circuit_breaker_triggered) break;
      await sleepJitter(1100, 1700);
      const cJson = await safeFetchJson(
        `https://www.instagram.com/api/v1/media/${pInfo.id}/comments/?can_support_threading=true`
      );
      for (const c of (cJson?.comments || [])) {
        recordComment(c, pInfo);
        if (Array.isArray(c.child_comments)) {
          for (const cc of c.child_comments) recordComment(cc, pInfo);
        } else if ((c.child_comment_count || 0) > 0 && c.pk) {
          const replyJson = await safeFetchJson(
            `https://www.instagram.com/api/v1/media/${pInfo.id}/comments/${c.pk}/child_comments/`
          );
          for (const rc of (replyJson?.child_comments || [])) recordComment(rc, pInfo);
        }
      }
    }

    // Probe top mutual friends' recent posts for target comments
    if (!result.circuit_breaker_triggered && (result.following.length > 0 || result.followers.length > 0)) {
      const flwSet = new Set(result.followers.map((f) => (f.username || "").toLowerCase()));
      const mutuals = result.following.filter((f) => flwSet.has((f.username || "").toLowerCase()));
      const probeFriends = (mutuals.length > 0 ? mutuals : result.following).slice(0, cfg.maxFriendProbes || 4);

      for (const friend of probeFriends) {
        if (result.circuit_breaker_triggered) break;
        if (!friend.pk) continue;
        await sleepJitter(1300, 2000);
        const fFeed = await safeFetchJson(`https://www.instagram.com/api/v1/feed/user/${friend.pk}/?count=3`);
        for (const fi of (fFeed?.items || [])) {
          if ((fi.comment_count || 0) > 0 && fi.pk && !result.circuit_breaker_triggered) {
            await sleepJitter(1000, 1600);
            const fCJson = await safeFetchJson(
              `https://www.instagram.com/api/v1/media/${fi.pk}/comments/?can_support_threading=true`
            );
            const pInfo = {
              code: fi.code || "",
              author: friend.username,
              caption: fi.caption?.text || "",
              image: fi.image_versions2?.candidates?.[0]?.url || "",
            };
            for (const fc of (fCJson?.comments || [])) {
              recordComment(fc, pInfo);
              if (Array.isArray(fc.child_comments)) {
                for (const fcc of fc.child_comments) recordComment(fcc, pInfo);
              }
            }
          }
        }
      }
    }
  }

  return result;
}
"""


async def collect_instagram_via_playwright(
    username: str,
    *,
    session_id: str | None = None,
    max_following_pages: int = 12,
    max_followers_pages: int = 8,
    max_comment_posts: int = 12,
    max_friend_probes: int = 4,
    max_highlight_trays: int = 6,
) -> dict[str, Any]:
    """
    Launch headless Chromium with injected sessionid, execute in-browser Instagram
    collection, enforce rate-guard cooldowns, and return raw collector payload.
    """
    clean_username = username.strip().lstrip("@").lower()
    token = get_effective_instagram_session(session_id)
    if not token:
        raise ValueError("No INSTAGRAM_SESSION_ID configured. Please provide a session ID first.")

    allowed, health = ig_rate_guard.try_acquire_scan(clean_username)
    if not allowed:
        raise RuntimeError(
            f"Rate guard active ({health['status']}): {health['reason']} "
            f"Wait {health['cooldown_remaining_seconds']}s."
        )

    from playwright.async_api import async_playwright

    decoded_token = unquote(token.strip())
    ds_user_id = decoded_token.split(":")[0] if ":" in decoded_token else ""

    circuit_triggered = False
    circuit_reason = ""

    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=True,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                ],
            )
            context = await browser.new_context(
                user_agent=_USER_AGENT,
                viewport={"width": 1440, "height": 900},
                locale="en-US",
            )
            await context.add_init_script(
                "Object.defineProperty(navigator, 'webdriver', { get: () => undefined });"
            )

            cookies = [
                {
                    "name": "sessionid",
                    "value": token.strip(),
                    "domain": ".instagram.com",
                    "path": "/",
                    "httpOnly": True,
                    "secure": True,
                    "sameSite": "None",
                }
            ]
            if ds_user_id:
                cookies.append(
                    {
                        "name": "ds_user_id",
                        "value": ds_user_id,
                        "domain": ".instagram.com",
                        "path": "/",
                        "secure": True,
                        "sameSite": "None",
                    }
                )
            await context.add_cookies(cookies)

            page = await context.new_page()
            try:
                await page.goto(
                    f"https://www.instagram.com/{clean_username}/",
                    wait_until="domcontentloaded",
                    timeout=25000,
                )
                await page.wait_for_timeout(1800)

                is_current_user = bool(ds_user_id and (clean_username in ("vernability0017",) or ds_user_id == "65837056544"))
                payload = await page.evaluate(
                    _BROWSER_COLLECT_SCRIPT,
                    {
                        "username": clean_username,
                        "currentUserId": ds_user_id,
                        "isCurrentUser": is_current_user,
                        "maxFollowingPages": max_following_pages,
                        "maxFollowersPages": max_followers_pages,
                        "maxCommentPosts": max_comment_posts,
                        "maxFriendProbes": max_friend_probes,
                        "maxHighlightTrays": max_highlight_trays,
                    },
                )
            finally:
                await context.close()
                await browser.close()

        circuit_triggered = bool(payload.get("circuit_breaker_triggered", False))
        circuit_reason = str(payload.get("circuit_breaker_reason") or "")
        payload.setdefault("collected_at_utc", datetime.now(timezone.utc).isoformat())
        return payload

    except Exception as exc:
        logger.warning(f"[PlaywrightCollector] Error collecting @{clean_username}: {exc}")
        raise
    finally:
        ig_rate_guard.record_scan_finished(
            circuit_triggered=circuit_triggered,
            reason=circuit_reason,
        )
