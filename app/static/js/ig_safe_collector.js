/**
 * OsintGpt Safe Browser-Side Instagram Collector
 *
 * Runs natively inside the user's logged-in Instagram browser tab using
 * same-origin fetch() calls with human-paced jitter delays and an automatic
 * circuit breaker (halts immediately on 429 / 401 / 403 / challenge_required).
 */
(async function () {
  "use strict";

  if (window.__OSINTGPT_COLLECTING__) {
    alert("OsintGpt Collector is already running on this tab!");
    return;
  }
  window.__OSINTGPT_COLLECTING__ = true;

  const cfg = Object.assign(
    {
      maxFollowingPages: 6, // 6 * 25 = 150 following accounts safely
      maxFollowersPages: 4, // 4 * 25 = 100 follower accounts safely
      maxHighlightTrays: 8,
      maxCommentPosts: 12,
      maxFriendCommentProbes: 3,
      minDelayMs: 1800,
      maxDelayMs: 3200,
      autoClipboard: true,
      onComplete: null,
    },
    window.__OSINTGPT_COLLECTOR_CONFIG__ || {}
  );

  const RESERVED_PATHS = new Set([
    "", "explore", "reels", "direct", "accounts", "p", "reel",
    "stories", "tv", "nametag", "directory", "about", "legal"
  ]);

  function detectTargetUsername() {
    if (cfg.targetUsername) return cfg.targetUsername.replace(/^@/, "").trim();
    const segs = window.location.pathname.split("/").filter(Boolean);
    if (segs.length > 0 && !RESERVED_PATHS.has(segs[0].toLowerCase())) {
      return segs[0].replace(/^@/, "").trim();
    }
    const manual = window.prompt("Enter target Instagram username (e.g. swaraj_wattamwar1):");
    return manual ? manual.replace(/^@/, "").trim() : "";
  }

  function getCookie(name) {
    const m = document.cookie.match(new RegExp("(?:^|;\\s*)" + name + "=([^;]*)"));
    return m ? decodeURIComponent(m[1]) : "";
  }

  function sleepJitter(minMs = cfg.minDelayMs, maxMs = cfg.maxDelayMs) {
    const ms = Math.floor(minMs + Math.random() * (maxMs - minMs));
    return new Promise((resolve) => setTimeout(resolve, ms));
  }

  // Build floating HUD overlay
  const oldHud = document.getElementById("osintgpt-safe-hud");
  if (oldHud) oldHud.remove();

  const hud = document.createElement("div");
  hud.id = "osintgpt-safe-hud";
  hud.style.cssText = [
    "position:fixed", "top:16px", "right:16px", "z-index:999999",
    "width:340px", "background:#0b1220", "color:#e2e8f0",
    "border:1px solid rgba(16,185,129,0.5)", "border-radius:10px",
    "box-shadow:0 12px 32px rgba(0,0,0,0.65)",
    "font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',monospace",
    "padding:14px", "font-size:12px", "line-height:1.45"
  ].join(";");

  hud.innerHTML = `
    <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:8px;border-bottom:1px solid rgba(255,255,255,0.1);padding-bottom:6px">
      <div style="font-weight:800;color:#10b981;letter-spacing:0.3px">🛡️ OSINTGPT SAFE COLLECTOR <span style="font-size:10px;opacity:0.75">v2.6 (Tagged &amp; Comment Hunter)</span></div>
      <button id="og-hud-close" style="background:none;border:none;color:#94a3b8;cursor:pointer;font-size:14px">✕</button>
    </div>
    <div id="og-hud-status" style="color:#38bdf8;font-weight:600;margin-bottom:6px">Initializing browser-native collector...</div>
    <div id="og-hud-stats" style="font-size:11px;color:#94a3b8;margin-bottom:8px">Target: resolving...</div>
    <div id="og-hud-actions" style="display:none;gap:6px;margin-top:8px"></div>
  `;
  document.body.appendChild(hud);

  document.getElementById("og-hud-close").onclick = () => {
    window.__OSINTGPT_COLLECTING__ = false;
    hud.remove();
  };

  function setStatus(msg, color = "#38bdf8") {
    const el = document.getElementById("og-hud-status");
    if (el) {
      el.textContent = msg;
      el.style.color = color;
    }
  }

  function updateStats(result) {
    const el = document.getElementById("og-hud-stats");
    if (el) {
      const targetCmts = result.comments.filter((c) => c.is_target).length;
      el.innerHTML = `
        Target: <b>@${result.username}</b><br>
        Posts: <b>${result.posts.length}</b> ·
        Following: <b>${result.following.length}</b> ·
        Followers: <b>${result.followers.length}</b> ·
        Tagged: <b>${result.tagged_posts.length}</b><br>
        Highlights: <b>${result.highlights.length}</b> (${result.highlight_items.length} frames) ·
        Comments: <b>${result.comments.length}</b> ${targetCmts > 0 ? `(<b style="color:#10b981">${targetCmts} by target!</b>)` : `(0 by target)`}
      `;
    }
  }

  const result = {
    source: "osintgpt_safe_browser_collector",
    collected_at_utc: new Date().toISOString(),
    username: "",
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

  const csrfToken = getCookie("csrftoken");
  const igHeaders = {
    "X-IG-App-ID": "936619743392459",
    "X-ASBD-ID": "129477",
    "X-IG-WWW-Claim": "0",
    "X-Requested-With": "XMLHttpRequest",
    "Accept": "*/*",
  };
  if (csrfToken) igHeaders["X-CSRFToken"] = csrfToken;

  function extractProfileFromDOM(fallbackUsername) {
    const normTarget = (fallbackUsername || "").toLowerCase().replace(/^@/, "").trim();
    const prof = {
      id: "",
      username: fallbackUsername,
      full_name: "",
      biography: "",
      external_url: "",
      follower_count: 0,
      following_count: 0,
      is_private: false,
      is_verified: false,
      profile_pic_url_hd: "",
    };

    // 1. JSON-LD Schema (only if it matches target username)
    try {
      const ldScripts = document.querySelectorAll('script[type="application/ld+json"]');
      for (const s of ldScripts) {
        const text = s.textContent?.trim();
        if (!text) continue;
        const parsed = JSON.parse(text);
        const entity = Array.isArray(parsed) ? parsed[0] : parsed;
        const alt = (entity?.alternateName || "").replace(/^@/, "").toLowerCase();
        if (entity && (!normTarget || alt === normTarget)) {
          if (entity.identifier?.["@value"]) prof.id = String(entity.identifier["@value"]);
          if (entity.name) prof.full_name = entity.name;
          if (entity.description) prof.biography = entity.description;
          if (entity.image) prof.profile_pic_url_hd = entity.image;
        }
      }
    } catch (_) {}

    // 2. React Fiber Traversal on Main/Header (NEVER break early on prof.id alone so we extract true follower & following counts!)
    try {
      const candidates = [
        document.querySelector("main"),
        document.querySelector("header"),
        document.querySelector("section"),
      ].filter(Boolean);

      for (const root of candidates) {
        if (prof.id && prof.follower_count > 0 && prof.following_count > 0) break;
        const els = [root, ...root.querySelectorAll("header, section, h2, ul")];
        for (const el of els) {
          const fiberKey = Object.keys(el).find(
            (k) => k.startsWith("__reactFiber$") || k.startsWith("__reactInternalInstance$")
          );
          if (!fiberKey) continue;
          let node = el[fiberKey];
          let depth = 0;
          while (node && depth < 35) {
            const p = node.memoizedProps;
            const s = node.memoizedState;
            const targetObjs = [p?.user, p?.profileUser, p?.userData, s?.user, p?.owner].filter(Boolean);
            for (const u of targetObjs) {
              const uName = (u.username || "").toLowerCase();
              if ((u.id || u.pk) && normTarget && uName === normTarget) {
                if (!prof.id) prof.id = String(u.id || u.pk);
                if (u.full_name && !prof.full_name) prof.full_name = u.full_name;
                if (u.biography && !prof.biography) prof.biography = u.biography;
                if (u.external_url && !prof.external_url) prof.external_url = u.external_url;
                if (u.profile_pic_url_hd || u.profile_pic_url) {
                  prof.profile_pic_url_hd = prof.profile_pic_url_hd || u.profile_pic_url_hd || u.profile_pic_url;
                }
                if (typeof u.is_private === "boolean") prof.is_private = Boolean(u.is_private);
                if (typeof u.is_verified === "boolean") prof.is_verified = Boolean(u.is_verified);
                if (u.edge_followed_by?.count != null) prof.follower_count = u.edge_followed_by.count;
                if (u.edge_follow?.count != null) prof.following_count = u.edge_follow.count;
                break;
              }
            }
            if (prof.follower_count > 0 && prof.following_count > 0 && prof.id) break;
            node = node.return;
            depth++;
          }
          if (prof.follower_count > 0 && prof.following_count > 0 && prof.id) break;
        }
      }
    } catch (_) {}

    // 3. Scan script tags ONLY for id/pk paired directly with target username
    if (!prof.id && normTarget) {
      const esc = normTarget.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      const reAfter = new RegExp(`"username"\\s*:\\s*"${esc}"[^{}]{0,250}?"(?:pk|id)"\\s*:\\s*"?(\\d{5,20})"?`, "i");
      const reBefore = new RegExp(`"(?:pk|id)"\\s*:\\s*"?(\\d{5,20})"?[^{}]{0,250}?"username"\\s*:\\s*"${esc}"`, "i");
      const scripts = Array.from(document.querySelectorAll("script:not([src])"));
      for (const s of scripts) {
        const text = s.textContent || "";
        const m = text.match(reAfter) || text.match(reBefore);
        if (m) {
          prof.id = m[1];
          break;
        }
      }
    }

    // 4. Live Rendered Header DOM Elements (bulletproof extraction)
    try {
      const parseCountText = (txt) => {
        if (!txt) return 0;
        const clean = String(txt).replace(/,/g, "").trim().toLowerCase();
        // Ignore mutual follower snippets (e.g. "+ 52 more", "52 others")
        if (clean.includes("more") || clean.includes("other")) return 0;
        const m = clean.match(/^([\d.]+)\s*([km])?\b/);
        if (!m) return 0;
        const n = parseFloat(m[1]);
        if (isNaN(n)) return 0;
        if (m[2] === "k") return Math.round(n * 1000);
        if (m[2] === "m") return Math.round(n * 1000000);
        return Math.round(n);
      };

      const header = document.querySelector("main header") || document.querySelector("header");
      if (header) {
        const img = header.querySelector("img");
        if (img?.src && !prof.profile_pic_url_hd) prof.profile_pic_url_hd = img.src;

        // Method 4A: Check ul > li elements in header (contains posts, followers, following)
        const listItems = Array.from(header.querySelectorAll("ul > li"));
        for (const li of listItems) {
          const txt = (li.innerText || "").trim();
          if (/\bfollowers?\b/i.test(txt) && !prof.follower_count) {
            const titleSpan = li.querySelector("span[title]");
            if (titleSpan) {
              const val = parseCountText(titleSpan.getAttribute("title"));
              if (val > 0) prof.follower_count = val;
            }
            if (!prof.follower_count) {
              const m = txt.match(/([\d,.]+\s*[km]?)\s+followers?\b/i);
              if (m) prof.follower_count = parseCountText(m[1]);
            }
          } else if (/\bfollowing\b/i.test(txt) && !prof.following_count) {
            const titleSpan = li.querySelector("span[title]");
            if (titleSpan) {
              const val = parseCountText(titleSpan.getAttribute("title"));
              if (val > 0) prof.following_count = val;
            }
            if (!prof.following_count) {
              const m = txt.match(/([\d,.]+\s*[km]?)\s+following\b/i);
              if (m) prof.following_count = parseCountText(m[1]);
            }
          }
        }

        // Method 4B: Specific anchor tags, explicitly excluding mutual links
        if (!prof.follower_count || !prof.following_count) {
          const links = Array.from(header.querySelectorAll("a[href*='/followers'], a[href*='/following']"));
          for (const a of links) {
            const href = a.getAttribute("href") || "";
            if (href.toLowerCase().includes("mutual")) continue;
            const inner = (a.innerText || "").trim();
            if (href.includes("/followers") && !prof.follower_count) {
              const t = a.querySelector("span[title]")?.getAttribute("title") || inner;
              const val = parseCountText(t);
              if (val > 0) prof.follower_count = val;
            } else if (href.includes("/following") && !prof.following_count) {
              const t = a.querySelector("span[title]")?.getAttribute("title") || inner;
              const val = parseCountText(t);
              if (val > 0) prof.following_count = val;
            }
          }
        }

        // Method 4C: Whole header regex fallback
        if (!prof.follower_count || !prof.following_count) {
          const headerTxt = header.innerText || "";
          const m1 = headerTxt.match(/([\d,.]+\s*[km]?)\s+followers?\b/i);
          const m2 = headerTxt.match(/([\d,.]+\s*[km]?)\s+following\b/i);
          if (m1 && !prof.follower_count) prof.follower_count = parseCountText(m1[1]);
          if (m2 && !prof.following_count) prof.following_count = parseCountText(m2[1]);
        }

        const bioDiv = header.querySelector("section > div:last-child");
        if (bioDiv && !prof.biography) {
          prof.biography = bioDiv.innerText || "";
        }
      }
    } catch (_) {}

    return prof;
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

  function extractPostsFromDOM() {
    const postEls = Array.from(document.querySelectorAll('a[href*="/p/"], a[href*="/reel/"]'));
    const posts = [];
    const seen = new Set();
    for (const a of postEls) {
      const href = a.getAttribute("href") || "";
      const m = href.match(/\/(?:p|reel)\/([A-Za-z0-9_-]+)/);
      const code = m ? m[1] : "";
      if (!code || seen.has(code)) continue;
      seen.add(code);
      const img = a.querySelector("img");
      posts.push({
        id: shortcodeToMediaId(code),
        code: code,
        display_url: img?.src || "",
        accessibility_caption: img?.alt || "",
      });
    }
    return posts;
  }

  async function safeFetchJson(url) {
    if (result.circuit_breaker_triggered) return null;
    try {
      const resp = await fetch(url, {
        method: "GET",
        credentials: "include",
        headers: igHeaders,
      });
      if (resp.status === 429 || resp.status === 401 || resp.status === 403) {
        result.circuit_breaker_triggered = true;
        result.circuit_breaker_reason = `HTTP ${resp.status} rate/auth shield`;
        return null;
      }
      if (!resp.ok) return null;
      const data = await resp.json();
      if (data && (data.challenge || data.message === "challenge_required" || data.require_login)) {
        result.circuit_breaker_triggered = true;
        result.circuit_breaker_reason = data.message || "Instagram checkpoint signal";
        return null;
      }
      return data;
    } catch (err) {
      return null;
    }
  }

  try {
    const username = detectTargetUsername();
    if (!username) {
      setStatus("❌ No target username selected.", "#ef4444");
      window.__OSINTGPT_COLLECTING__ = false;
      return;
    }
    result.username = username;
    updateStats(result);

    // 1. Profile & PK Resolution (API -> Topsearch -> DOM/React-Fiber fallback)
    setStatus(`1/6 Resolving profile @${username}...`);
    let userObj = null;
    const profJson = await safeFetchJson(
      `https://www.instagram.com/api/v1/users/web_profile_info/?username=${encodeURIComponent(username)}`
    );
    if (profJson?.data?.user?.id) {
      userObj = profJson.data.user;
    }

    if (!userObj) {
      const uInfoJson = await safeFetchJson(
        `https://www.instagram.com/api/v1/users/${encodeURIComponent(username)}/usernameinfo/`
      );
      if (uInfoJson?.user?.pk || uInfoJson?.user?.id) {
        const u = uInfoJson.user;
        userObj = {
          id: String(u.pk || u.id),
          username: u.username || username,
          full_name: u.full_name || "",
          biography: u.biography || "",
          external_url: u.external_url || "",
          is_private: Boolean(u.is_private),
          is_verified: Boolean(u.is_verified),
          profile_pic_url_hd: u.hd_profile_pic_url_info?.url || u.profile_pic_url || "",
          edge_followed_by: { count: u.follower_count },
          edge_follow: { count: u.following_count },
        };
      }
    }

    if (!userObj) {
      const searchJson = await safeFetchJson(
        `https://www.instagram.com/api/v1/web/search/topsearch/?query=${encodeURIComponent(username)}`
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

    const domProf = extractProfileFromDOM(username);

    // Fresh SSR HTML fallback if PK is still missing (e.g. SPA navigation)
    if (!userObj && !domProf.id) {
      try {
        const htmlResp = await fetch(`https://www.instagram.com/${encodeURIComponent(username)}/`, {
          method: "GET",
          credentials: "include",
        });
        if (htmlResp.ok) {
          const html = await htmlResp.text();
          const esc = username.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
          const m =
            html.match(new RegExp(`"username"\\s*:\\s*"${esc}"[^{}]{0,300}?"(?:pk|id)"\\s*:\\s*"?(\\d{5,20})"?`, "i")) ||
            html.match(new RegExp(`"(?:pk|id)"\\s*:\\s*"?(\\d{5,20})"?[^{}]{0,300}?"username"\\s*:\\s*"${esc}"`, "i")) ||
            html.match(/"profile_id"\s*:\s*"?(\d{5,20})"?/);
          if (m) domProf.id = m[1];
        }
      } catch (_) {}
    }

    result.username = username;

    let pk = "";
    if (userObj && (userObj.id || userObj.pk)) {
      pk = String(userObj.id || userObj.pk);
      result.profile = {
        id: pk,
        username: userObj.username || username,
        full_name: userObj.full_name || domProf.full_name || "",
        biography: userObj.biography || domProf.biography || "",
        external_url: userObj.external_url || domProf.external_url || "",
        follower_count: (userObj.edge_followed_by?.count != null && userObj.edge_followed_by.count > 0)
          ? userObj.edge_followed_by.count
          : (domProf.follower_count || 0),
        following_count: (userObj.edge_follow?.count != null && userObj.edge_follow.count > 0)
          ? userObj.edge_follow.count
          : (domProf.following_count || 0),
        is_private: Boolean(userObj.is_private),
        is_verified: Boolean(userObj.is_verified),
        profile_pic_url_hd: userObj.profile_pic_url_hd || userObj.profile_pic_url || domProf.profile_pic_url_hd || "",
      };
    } else if (domProf.id || domProf.profile_pic_url_hd || domProf.follower_count > 0 || domProf.full_name || domProf.biography) {
      pk = domProf.id || "";
      result.profile = domProf;
    } else {
      setStatus("❌ Could not resolve profile. Are you on the user's profile page?", "#ef4444");
      window.__OSINTGPT_COLLECTING__ = false;
      return;
    }
    updateStats(result);

    async function collectFriendships(kind, maxPages, label, destArr) {
      let nextMaxId = null;
      for (let page = 1; page <= maxPages; page++) {
        if (result.circuit_breaker_triggered) break;
        await sleepJitter();
        setStatus(`${label} (page ${page}/${maxPages})...`);
        const fUrl = new URL(`https://www.instagram.com/api/v1/friendships/${pk}/${kind}/`);
        fUrl.searchParams.set("count", "25");
        if (nextMaxId) fUrl.searchParams.set("max_id", String(nextMaxId));

        const fJson = await safeFetchJson(fUrl.toString());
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
        updateStats(result);
        nextMaxId = fJson?.next_max_id;
        if (!nextMaxId || users.length === 0) break;
      }
    }

    // 2. Following & Followers Lists (human-paced pagination)
    if (!result.circuit_breaker_triggered && !result.profile.is_private && pk) {
      if (cfg.maxFollowingPages > 0) {
        await collectFriendships("following", cfg.maxFollowingPages, "2/6 Collecting following list", result.following);
      }
      if (!result.circuit_breaker_triggered && cfg.maxFollowersPages > 0) {
        await collectFriendships("followers", cfg.maxFollowersPages, "2/6 Collecting followers list", result.followers);
      }
    }

    // 2b. Target's Published Posts & Content Activity
    if (!result.circuit_breaker_triggered) {
      setStatus("2.5/6 Harvesting target published posts...");
      const domPosts = extractPostsFromDOM();
      for (const dp of domPosts) {
        if (!result.posts.some((p) => p.code === dp.code)) {
          result.posts.push({
            pk: dp.id || shortcodeToMediaId(dp.code),
            code: dp.code,
            post_url: `https://www.instagram.com/p/${dp.code}/`,
            caption: dp.accessibility_caption || "",
            image_url: dp.display_url || "",
            comment_count: 1,
            is_video: false,
          });
        }
      }

      if (pk) {
        const feedJson = await safeFetchJson(`https://www.instagram.com/api/v1/feed/user/${pk}/?count=18`);
        const feedItems = feedJson?.items || [];
        for (const fi of feedItems) {
          const code = fi.code || "";
          if (!code) continue;
          const existing = result.posts.find((p) => p.code === code);
          const cText = fi.caption?.text || "";
          const locName = fi.location?.name || "";
          const lCount = fi.like_count || 0;
          const cCount = fi.comment_count || 0;
          const dtStr = fi.taken_at ? new Date(fi.taken_at * 1000).toISOString() : "";
          const img = fi.image_versions2?.candidates?.[0]?.url || "";
          const tags = (fi.usertags?.in || []).map((t) => t.user?.username).filter(Boolean);
          if (existing) {
            if (cText) existing.caption = cText;
            if (locName) existing.location = locName;
            if (lCount) existing.like_count = lCount;
            if (cCount) existing.comment_count = cCount;
            if (dtStr) existing.taken_at = dtStr;
            if (tags.length) existing.tagged_users = tags;
            if (img && !existing.image_url) existing.image_url = img;
          } else {
            result.posts.push({
              pk: String(fi.pk || fi.id || shortcodeToMediaId(code)),
              code: code,
              post_url: `https://www.instagram.com/p/${code}/`,
              caption: cText,
              location: locName,
              like_count: lCount,
              comment_count: cCount,
              taken_at: dtStr,
              image_url: img,
              tagged_users: tags,
              is_video: Boolean(fi.media_type === 2),
            });
          }
        }
      }
      updateStats(result);
    }

    // 3. Tagged Candid Posts
    if (!result.circuit_breaker_triggered) {
      await sleepJitter();
      setStatus("3/6 Collecting tagged candid photos...");
      const ownCodes = new Set(result.posts.map((p) => p.code));

      // Method A: Click Tagged tab on page
      const taggedLink =
        document.querySelector(`a[href*="/${username}/tagged"]`) ||
        document.querySelector('a[href*="/tagged"], a[href$="/tagged/"]');

      if (taggedLink) {
        try {
          taggedLink.click();
          for (let w = 0; w < 12; w++) {
            await sleepJitter(300, 450);
            const tLinks = Array.from(document.querySelectorAll('main a[href*="/p/"], main a[href*="/reel/"]'));
            for (const a of tLinks) {
              const href = a.getAttribute("href") || "";
              const m = href.match(/\/(?:p|reel)\/([A-Za-z0-9_-]+)/);
              const code = m ? m[1] : "";
              if (!code || ownCodes.has(code) || result.tagged_posts.some((tp) => tp.code === code)) continue;
              const img = a.querySelector("img");
              result.tagged_posts.push({
                pk: shortcodeToMediaId(code),
                code: code,
                post_url: `https://www.instagram.com/p/${code}/`,
                author: { username: "tagged_collaborator" },
                caption: img?.alt || "Tagged candid post",
                image_url: img?.src || "",
                comment_count: 1,
              });
            }
            if (result.tagged_posts.length > 0) break;
          }
          updateStats(result);
        } catch (_) {}
        finally {
          const postsTab =
            document.querySelector(`a[href="/${username}/"]`) ||
            document.querySelector('a[href$="/"]:not([href*="tagged"]):not([href*="reels"])');
          if (postsTab) {
            postsTab.click();
            await sleepJitter(800, 1200);
          }
        }
      }

      // Method B: Mobile / Web usertags feed
      if (pk && result.tagged_posts.length === 0) {
        const tagJson =
          (await safeFetchJson(`https://www.instagram.com/api/v1/usertags/${pk}/feed/?count=24`)) ||
          (await safeFetchJson(`https://i.instagram.com/api/v1/usertags/${pk}/feed/?count=24`));
        if (tagJson?.items && tagJson.items.length > 0) {
          result.tagged_posts = tagJson.items.slice(0, 24);
          updateStats(result);
        }
      }
    }

    // 4. Story Highlights & Frames
    if (!result.circuit_breaker_triggered && pk) {
      await sleepJitter();
      setStatus("4/6 Collecting story highlights...");
      const trayJson = await safeFetchJson(`https://www.instagram.com/api/v1/highlights/${pk}/highlights_tray/`);
      const trays = trayJson?.tray || [];
      result.highlights = trays.map((t) => ({
        id: String(t.id || ""),
        title: t.title || "Highlight",
        cover_url: t.cover_media?.cropped_image_version?.url || "",
        media_count: t.media_count || 0,
      }));
      updateStats(result);

      const topTrays = trays.slice(0, cfg.maxHighlightTrays);
      for (let i = 0; i < topTrays.length; i += 4) {
        if (result.circuit_breaker_triggered) break;
        const chunk = topTrays.slice(i, i + 4);
        const idsParam = chunk.map((t) => encodeURIComponent(t.id)).join("&reel_ids=");
        await sleepJitter();
        setStatus(`4/6 Fetching story frames (${Math.min(i + 4, topTrays.length)}/${topTrays.length} trays)...`);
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
        updateStats(result);
      }
    }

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

    // 5. Comments & Media Sampling (Target's own posts + tagged candid posts + DOM posts)
    if (!result.circuit_breaker_triggered) {
      await sleepJitter();
      setStatus("5/6 Auditing recent posts & comment threads...");
      let ownPosts = [];
      if (pk) {
        const feedJson = await safeFetchJson(`https://www.instagram.com/api/v1/feed/user/${pk}/?count=10`);
        ownPosts = feedJson?.items || [];
      }

      const postsToCheck = [];
      for (const op of ownPosts) {
        postsToCheck.push({
          id: String(op.pk || op.id || ""),
          code: op.code || "",
          author: username,
          caption: op.caption?.text || "",
          image: op.image_versions2?.candidates?.[0]?.url || "",
          comment_count: op.comment_count || 0,
        });
      }

      // Add posts visible on page DOM
      const domPosts = extractPostsFromDOM();
      for (const dp of domPosts) {
        if (!postsToCheck.some((p) => p.code === dp.code)) {
          postsToCheck.push({
            id: dp.id || shortcodeToMediaId(dp.code),
            code: dp.code,
            author: username,
            caption: dp.accessibility_caption || "",
            image: dp.display_url || "",
            comment_count: 1,
          });
        }
      }

      for (const p of result.posts) {
        if (!postsToCheck.some((pt) => pt.code === p.code)) {
          postsToCheck.push({
            id: String(p.pk || shortcodeToMediaId(p.code) || ""),
            code: p.code,
            author: username,
            caption: p.caption || "",
            image: p.image_url || "",
            comment_count: p.comment_count || 1,
          });
        }
      }

      // Prioritize tagged candid posts to inspect for target comments!
      for (const tp of result.tagged_posts) {
        const tpCode = tp.code || "";
        if (!postsToCheck.some((p) => p.code === tpCode)) {
          const tpAuthor = tp.user?.username || tp.author?.username || "friend";
          postsToCheck.push({
            id: String(tp.pk || tp.id || shortcodeToMediaId(tpCode) || ""),
            code: tpCode,
            author: tpAuthor,
            caption: tp.caption?.text || tp.caption || "",
            image: tp.image_versions2?.candidates?.[0]?.url || tp.image_url || "",
            comment_count: tp.comment_count || 1,
          });
        }
      }

      const cappedPosts = postsToCheck.filter((p) => p.comment_count > 0).slice(0, cfg.maxCommentPosts);
      for (let idx = 0; idx < cappedPosts.length; idx++) {
        if (result.circuit_breaker_triggered) break;
        const pInfo = cappedPosts[idx];
        await sleepJitter(1400, 2200);
        setStatus(`5/6 Auditing comments on post ${idx + 1}/${cappedPosts.length}...`);

        let cJson = null;
        if (pInfo.id) {
          cJson = await safeFetchJson(
            `https://www.instagram.com/api/v1/media/${pInfo.id}/comments/?can_support_threading=true`
          );
        }

        for (const c of (cJson?.comments || [])) {
          recordComment(c, pInfo);
          // Check threaded replies for target replies!
          if (Array.isArray(c.child_comments)) {
            for (const cc of c.child_comments) {
              recordComment(cc, pInfo);
            }
          } else if ((c.child_comment_count || 0) > 0 && c.pk && pInfo.id) {
            const replyJson = await safeFetchJson(
              `https://www.instagram.com/api/v1/media/${pInfo.id}/comments/${c.pk}/child_comments/`
            );
            for (const rc of (replyJson?.child_comments || [])) {
              recordComment(rc, pInfo);
            }
          }
        }
        updateStats(result);
      }
    }

    // 6. Cross-Friend Comment Hunter (Sample top mutuals/friends to find comments by target)
    if (!result.circuit_breaker_triggered && (result.following.length > 0 || result.followers.length > 0)) {
      const flwSet = new Set(result.followers.map((f) => (f.username || "").toLowerCase()));
      const mutuals = result.following.filter((f) => flwSet.has((f.username || "").toLowerCase()));
      const probeFriends = (mutuals.length > 0 ? mutuals : result.following).slice(
        0,
        cfg.maxFriendCommentProbes || 4
      );

      for (let fIdx = 0; fIdx < probeFriends.length; fIdx++) {
        if (result.circuit_breaker_triggered) break;
        const friend = probeFriends[fIdx];
        if (!friend.username) continue;
        await sleepJitter(1600, 2400);
        setStatus(`6/6 Checking ${friend.username}'s posts for comments by @${username}...`);

        try {
          if (!friend.pk) continue;
          const fFeed = await safeFetchJson(
            `https://www.instagram.com/api/v1/feed/user/${encodeURIComponent(friend.pk)}/?count=4`
          );
          const fItems = fFeed?.items || [];
          for (const fi of fItems) {
            if ((fi.comment_count || 0) > 0 && fi.pk) {
              await sleepJitter(1200, 1800);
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
                  for (const fcc of fc.child_comments) {
                    recordComment(fcc, pInfo);
                  }
                } else if ((fc.child_comment_count || 0) > 0 && fc.pk) {
                  const fReplies = await safeFetchJson(
                    `https://www.instagram.com/api/v1/media/${fi.pk}/comments/${fc.pk}/child_comments/`
                  );
                  for (const frc of (fReplies?.child_comments || [])) {
                    recordComment(frc, pInfo);
                  }
                }
              }
              updateStats(result);
            }
          }
        } catch (_) {}
      }
    }

    // Done
    window.__OSINTGPT_LAST_COLLECTION__ = result;
    const jsonStr = JSON.stringify(result);

    if (typeof cfg.onComplete === "function") {
      setStatus("✅ Collection complete! Syncing to OsintGpt...", "#10b981");
      cfg.onComplete(result);
    } else if (typeof chrome !== "undefined" && chrome.runtime && typeof chrome.runtime.sendMessage === "function") {
      setStatus("✅ Collection complete! Sending directly to OsintGpt...", "#10b981");
      chrome.runtime.sendMessage({ type: "OSINTGPT_IG_COLLECTED", payload: result }, (resp) => {
        if (resp && resp.ok) {
          setStatus("✅ Synced! Opening OsintGpt dossier...", "#10b981");
        } else {
          setStatus("⚠️ Sync warning: " + (resp?.error || "Check OsintGpt server URL"), "#f59e0b");
        }
      });
    } else {
      let copied = false;
      if (cfg.autoClipboard && navigator.clipboard && navigator.clipboard.writeText) {
        try {
          await navigator.clipboard.writeText(jsonStr);
          copied = true;
        } catch (_) {}
      }

      setStatus(
        result.circuit_breaker_triggered
          ? `⚠️ Paused safely (${result.circuit_breaker_reason}). Partial data ready!`
          : copied
            ? "✅ Done! JSON copied to clipboard — paste in OsintGpt!"
            : "✅ Done! Click 'Copy JSON' below and paste in OsintGpt.",
        result.circuit_breaker_triggered ? "#f59e0b" : "#10b981"
      );

      const actionsEl = document.getElementById("og-hud-actions");
      if (actionsEl) {
        actionsEl.style.display = "flex";
        const copyBtn = document.createElement("button");
        copyBtn.textContent = copied ? "✓ Copied JSON (Copy Again)" : "📋 Copy Collected JSON";
        copyBtn.style.cssText = "flex:1;padding:7px 10px;background:#10b981;color:#0f172a;font-weight:700;border:none;border-radius:6px;cursor:pointer;font-size:11px";
        copyBtn.onclick = async () => {
          try {
            await navigator.clipboard.writeText(jsonStr);
            copyBtn.textContent = "✓ Copied!";
          } catch (_) {
            window.prompt("Copy this JSON (Cmd+C / Ctrl+C):", jsonStr);
          }
        };
        actionsEl.appendChild(copyBtn);
      }
    }
  } finally {
    window.__OSINTGPT_COLLECTING__ = false;
  }
})();
