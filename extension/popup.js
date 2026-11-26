const RESERVED = new Set([
  "", "explore", "reels", "direct", "accounts", "p", "reel",
  "stories", "tv", "nametag", "directory", "about", "legal"
]);

document.addEventListener("DOMContentLoaded", async () => {
  const targetInfo = document.getElementById("target-info");
  const serverInput = document.getElementById("server-url");
  const pagesInput = document.getElementById("max-pages");
  const followerPagesInput = document.getElementById("max-follower-pages");
  const commentsInput = document.getElementById("max-comments");
  const probesInput = document.getElementById("max-probes");
  const runBtn = document.getElementById("run-btn");
  const statusEl = document.getElementById("status");

  const stored = await chrome.storage.local.get(["osintgptServerUrl", "maxPages", "maxFollowerPages", "maxComments", "maxProbes"]);
  if (stored.osintgptServerUrl) serverInput.value = stored.osintgptServerUrl;
  if (stored.maxPages) pagesInput.value = stored.maxPages;
  if (stored.maxFollowerPages !== undefined) followerPagesInput.value = stored.maxFollowerPages;
  if (stored.maxComments) commentsInput.value = stored.maxComments;
  if (stored.maxProbes !== undefined) probesInput.value = stored.maxProbes;

  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab || !tab.url || !tab.url.startsWith("https://www.instagram.com/")) {
    targetInfo.innerHTML = "❌ Open a logged-in <b>instagram.com/&lt;username&gt;</b> profile tab first.";
    return;
  }

  const u = new URL(tab.url);
  const segs = u.pathname.split("/").filter(Boolean);
  const detected = segs.length > 0 && !RESERVED.has(segs[0].toLowerCase()) ? segs[0] : "";

  targetInfo.innerHTML = detected
    ? `🎯 Detected Target: <b>@${detected}</b><br><span style="color:#94a3b8;font-size:10px">Real Chrome TLS · Home IP · Paced Delays</span>`
    : `🌐 On Instagram Feed — collector will prompt for target handle.`;

  runBtn.disabled = false;

  runBtn.onclick = async () => {
    const serverUrl = serverInput.value.trim().replace(/\/+$/, "");
    const maxFollowingPages = Math.max(1, Math.min(20, parseInt(pagesInput.value, 10) || 6));
    const maxFollowersPages = Math.max(0, Math.min(20, parseInt(followerPagesInput.value, 10) || 4));
    const maxCommentPosts = Math.max(1, Math.min(30, parseInt(commentsInput.value, 10) || 16));
    const maxFriendCommentProbes = Math.max(0, Math.min(10, parseInt(probesInput.value, 10) || 4));

    await chrome.storage.local.set({
      osintgptServerUrl: serverUrl,
      maxPages: maxFollowingPages,
      maxFollowerPages: maxFollowersPages,
      maxComments: maxCommentPosts,
      maxProbes: maxFriendCommentProbes,
    });

    runBtn.disabled = true;
    statusEl.textContent = "⏳ Launching safe collector HUD on Instagram tab...";

    chrome.runtime.sendMessage(
      {
        type: "START_COLLECTION",
        tabId: tab.id,
        serverUrl,
        config: {
          targetUsername: detected || undefined,
          maxFollowingPages,
          maxFollowersPages,
          maxCommentPosts,
          maxFriendCommentProbes,
        },
      },
      (resp) => {
        if (resp && resp.started) {
          statusEl.textContent = "✅ Collector running on page! OsintGpt tab will open automatically once done.";
        } else {
          statusEl.textContent = "❌ Error: " + (resp?.error || "Failed to inject script");
          runBtn.disabled = false;
        }
      }
    );
  };
});
