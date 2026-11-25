chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.type === "START_COLLECTION") {
    (async () => {
      try {
        await chrome.storage.local.set({ activeServerUrl: msg.serverUrl });
        await chrome.scripting.executeScript({
          target: { tabId: msg.tabId },
          func: (cfg) => {
            window.__OSINTGPT_COLLECTOR_CONFIG__ = cfg;
          },
          args: [msg.config || {}],
        });
        await chrome.scripting.executeScript({
          target: { tabId: msg.tabId },
          files: ["collector.js"],
        });
        sendResponse({ started: true });
      } catch (err) {
        sendResponse({ started: false, error: err.message });
      }
    })();
    return true;
  }

  if (msg.type === "OSINTGPT_IG_COLLECTED") {
    (async () => {
      try {
        const stored = await chrome.storage.local.get(["activeServerUrl", "osintgptServerUrl"]);
        const serverUrl = (stored.activeServerUrl || stored.osintgptServerUrl || "http://127.0.0.1:8000").replace(/\/+$/, "");

        const resp = await fetch(`${serverUrl}/api/chat/ingest-ig-collector`, {
          method: "POST",
          credentials: "include",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ collector_data: msg.payload }),
        });

        if (!resp.ok) {
          const errText = await resp.text();
          sendResponse({ ok: false, error: `HTTP ${resp.status}: ${errText.slice(0, 120)}` });
          return;
        }

        const data = await resp.json();
        const convId = data.conversation_id;
        const targetUrl = convId ? `${serverUrl}/chat?c=${encodeURIComponent(convId)}` : `${serverUrl}/chat`;

        await chrome.tabs.create({ url: targetUrl });
        sendResponse({ ok: true, conversation_id: convId });
      } catch (err) {
        sendResponse({ ok: false, error: err.message });
      }
    })();
    return true;
  }
});
