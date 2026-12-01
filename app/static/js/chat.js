
// ────────────────────────────────────────────────────────────────
// ARGUS PRELOADER & INTEL HUB TOGGLE
// ────────────────────────────────────────────────────────────────
function toggleReconHub(forceOpen) {
  const hub = document.getElementById("recon-hub");
  const layout = document.querySelector(".chat-layout");
  const toggleBtn = document.getElementById("hub-toggle-btn") || document.getElementById("recon-hub-toggle");
  const toggleText = document.getElementById("hub-toggle-btn-label") || document.getElementById("recon-toggle-text");
  if (!hub) return;

  let shouldCollapse;
  if (typeof forceOpen === "boolean") {
    shouldCollapse = !forceOpen;
  } else {
    shouldCollapse = !hub.classList.contains("is-collapsed");
  }

  if (shouldCollapse) {
    hub.classList.add("is-collapsed");
    if (layout) layout.classList.add("hub-collapsed");
    if (toggleText) toggleText.textContent = "[ ⌖ SHOW INTEL ]";
    if (toggleBtn) {
      toggleBtn.classList.remove("active");
      toggleBtn.classList.add("active-collapsed");
    }
    localStorage.setItem("argus_intel_hub_collapsed", "true");
  } else {
    hub.classList.remove("is-collapsed");
    if (layout) layout.classList.remove("hub-collapsed");
    if (toggleText) toggleText.textContent = "[ ⌖ HIDE INTEL ]";
    if (toggleBtn) {
      toggleBtn.classList.add("active");
      toggleBtn.classList.remove("active-collapsed");
    }
    localStorage.setItem("argus_intel_hub_collapsed", "false");
  }
}
window.toggleReconHub = toggleReconHub;

function initReconHubToggle() {
  const isExplicitlyCollapsed = localStorage.getItem("argus_intel_hub_collapsed") === "true";
  const isSmallScreen = window.innerWidth < 1080;
  // If small screen or user explicitly collapsed it, collapse it; otherwise default to OPEN on desktop!
  if (isExplicitlyCollapsed || isSmallScreen) {
    toggleReconHub(false);
  } else {
    toggleReconHub(true);
  }
}

window.togglePreloaderAudio = function(e) {
  if (e) e.stopPropagation();
  const video = document.getElementById("preloader-video");
  const audio = document.getElementById("preloader-audio");
  const btn = document.getElementById("preloader-sound-btn");
  if (!video) return;

  const isMuted = video.muted;
  if (isMuted) {
    video.muted = false;
    video.volume = 1.0;
    if (audio) {
      audio.currentTime = video.currentTime || 0;
      audio.volume = 1.0;
      audio.play().catch(() => {});
    }
    if (btn) btn.textContent = "[ 🔊 SFX: ACTIVE ]";
  } else {
    video.muted = true;
    if (audio) {
      try { audio.pause(); } catch (_) {}
    }
    if (btn) btn.textContent = "[ 🔇 SFX: MUTED ]";
  }
};

function initArgusPreloader() {
  const preloader = document.getElementById("argus-preloader");
  if (!preloader) return;

  const video = document.getElementById("preloader-video");
  const audio = document.getElementById("preloader-audio");
  const fill = document.getElementById("preloader-video-fill");
  const hudStatus = document.getElementById("preloader-hud-status");
  const soundBtn = document.getElementById("preloader-sound-btn");

  let dismissed = false;
  window.dismissArgusPreloader = function() {
    if (dismissed) return;
    dismissed = true;
    if (video) {
      try { video.pause(); } catch (_) {}
    }
    if (audio) {
      try {
        if (window.gsap) {
          gsap.to(audio, { volume: 0, duration: 0.4, onComplete: () => { try { audio.pause(); } catch(_) {} } });
        } else {
          audio.pause();
        }
      } catch (_) {}
    }
    if (window.gsap) {
      gsap.to(preloader, {
        opacity: 0,
        scale: 0.98,
        duration: 0.6,
        ease: "power2.inOut",
        onComplete: () => {
          preloader.style.display = "none";
        }
      });
    } else {
      preloader.style.opacity = "0";
      preloader.style.transition = "opacity 0.5s ease";
      setTimeout(() => { preloader.style.display = "none"; }, 500);
    }
  };

  const syncAndPlayAudio = () => {
    if (audio && video) {
      audio.currentTime = video.currentTime || 0;
      audio.volume = 1.0;
      audio.play().catch(() => {});
    }
  };

  // User gesture unlocks unmuted audio seamlessly
  const unlockAudio = () => {
    if (video) {
      video.muted = false;
      video.volume = 1.0;
    }
    syncAndPlayAudio();
    if (soundBtn) soundBtn.textContent = "[ 🔊 SFX: ACTIVE ]";
    window.removeEventListener("click", unlockAudio);
    window.removeEventListener("keydown", unlockAudio);
    window.removeEventListener("touchstart", unlockAudio);
  };
  window.addEventListener("click", unlockAudio, { once: true });
  window.addEventListener("keydown", unlockAudio, { once: true });
  window.addEventListener("touchstart", unlockAudio, { once: true });

  if (video) {
    video.addEventListener("timeupdate", () => {
      if (video.duration && fill) {
        const pct = (video.currentTime / video.duration) * 100;
        fill.style.width = pct + "%";
        if (pct > 25 && pct <= 65 && hudStatus) {
          hudStatus.textContent = "ARGUS OWL GLIDER DEPLOYED // ENGAGING AIRSPACE...";
        } else if (pct > 65 && hudStatus) {
          hudStatus.textContent = "ARGUS EMBLEM SECURED // SYSTEM RECON READY";
        }
      }
    });

    video.addEventListener("ended", () => {
      setTimeout(window.dismissArgusPreloader, 600);
    });

    // Try unmuted first; fallback to muted if browser blocks autoplay policy
    video.muted = false;
    video.volume = 1.0;
    const playPromise = video.play();
    if (playPromise !== undefined) {
      playPromise.then(() => {
        syncAndPlayAudio();
      }).catch(() => {
        // Autoplay policy prevented unmuted audio
        video.muted = true;
        video.play().catch(() => {
          setTimeout(window.dismissArgusPreloader, 3200);
        });
        if (soundBtn) soundBtn.textContent = "[ 🔇 TAP FOR SFX ]";
      });
    }
  } else {
    setTimeout(window.dismissArgusPreloader, 1500);
  }
}

// ────────────────────────────────────────────────────────────────
// SENTINEL PERCHED OWL BLINKING MECHANISM
// ────────────────────────────────────────────────────────────────
function initSentinelOwlBlink() {
  const leftUpper = document.querySelector(".eye-socket-left .eyelid-upper");
  const leftLower = document.querySelector(".eye-socket-left .eyelid-lower");
  const rightUpper = document.querySelector(".eye-socket-right .eyelid-upper");
  const rightLower = document.querySelector(".eye-socket-right .eyelid-lower");
  const leftGlow = document.querySelector(".eye-socket-left .sentinel-ocular-glow");
  const rightGlow = document.querySelector(".eye-socket-right .sentinel-ocular-glow");

  if (!leftUpper || !rightUpper) return;

  function doBlink(isDouble) {
    // Close eyelids
    leftUpper.style.transform = "scaleY(1)";
    if (leftLower) leftLower.style.transform = "scaleY(1)";
    rightUpper.style.transform = "scaleY(1)";
    if (rightLower) rightLower.style.transform = "scaleY(1)";
    if (leftGlow) leftGlow.style.opacity = "0";
    if (rightGlow) rightGlow.style.opacity = "0";

    setTimeout(() => {
      // Open eyelids
      leftUpper.style.transform = "scaleY(0)";
      if (leftLower) leftLower.style.transform = "scaleY(0)";
      rightUpper.style.transform = "scaleY(0)";
      if (rightLower) rightLower.style.transform = "scaleY(0)";
      if (leftGlow) leftGlow.style.opacity = "1";
      if (rightGlow) rightGlow.style.opacity = "1";

      if (isDouble) {
        setTimeout(() => {
          // Secondary quick flutter
          leftUpper.style.transform = "scaleY(0.85)";
          rightUpper.style.transform = "scaleY(0.85)";
          setTimeout(() => {
            leftUpper.style.transform = "scaleY(0)";
            rightUpper.style.transform = "scaleY(0)";
          }, 80);
        }, 120);
      }
    }, 110);
  }

  // Periodic random blinking loop (every 3 to 5.5 seconds)
  function scheduleNextBlink() {
    const delay = Math.floor(Math.random() * 2500) + 3000;
    setTimeout(() => {
      const isDouble = Math.random() > 0.65;
      doBlink(isDouble);
      scheduleNextBlink();
    }, delay);
  }
  scheduleNextBlink();

  // Attentive blink when typing in composer
  const ta = document.getElementById("composer-textarea");
  if (ta) {
    let lastTypingBlink = 0;
    ta.addEventListener("input", () => {
      const now = Date.now();
      if (now - lastTypingBlink > 2800) {
        lastTypingBlink = now;
        doBlink(true);
      }
    });
  }
}
window.initSentinelOwlBlink = initSentinelOwlBlink;

/* ================================================================
   OsintGpt Chat UI — JavaScript
   State machine, polling, activity timeline, report renderer
   ================================================================ */

"use strict";

// ────────────────────────────────────────────────────────────────
// State
// ────────────────────────────────────────────────────────────────
const State = {
  conversationId: null,
  phase: "idle",          // idle | extracting | planning | approval | running | done
  pollTimer: null,
  pollInterval: 1800,     // ms
  inputLocked: false,
  abortController: null,
  activeTypingId: null,
  userStopped: false,
  selectedDepth: 1,       // 1 | 2 | 3 | 4
  selectedScope: "all",
  lastTargetQuery: "",
  extractedClues: [],
  renderedCardKeys: new Set(),
  mapInstance: null,
  mapMarkersGroup: null,
  activityChartInstance: null,
  activeIntelTab: "footprint",
  rawConversations: [],
};

// ────────────────────────────────────────────────────────────────
// DOM refs
// ────────────────────────────────────────────────────────────────
const Dom = {};

function initDom() {
  Dom.stream       = document.getElementById("message-stream");
  Dom.welcomeState = document.getElementById("welcome-state");
  Dom.textarea     = document.getElementById("composer-textarea");
  Dom.sendBtn      = document.getElementById("send-btn");
  Dom.attachBtn    = document.getElementById("attach-btn");
  Dom.stopBtn      = document.getElementById("stop-btn");
  Dom.fileInput    = document.getElementById("file-input");
  Dom.toasts       = document.getElementById("toast-container");
  Dom.headerStatus = document.getElementById("header-status-label");
  Dom.statusDot    = document.getElementById("status-dot");

  // Live Recon Hub DOM
  Dom.hubTargetVal       = document.getElementById("hub-target-val");
  Dom.hubTargetType      = document.getElementById("hub-target-type");
  Dom.hubTargetConf      = document.getElementById("hub-target-conf");
  Dom.hubDiscoveredGrid  = document.getElementById("hub-discovered-grid");
  Dom.hubFootprintCount  = document.getElementById("hub-footprint-count");
  Dom.hubEngineStatus    = document.getElementById("hub-engine-status");
  Dom.hubEmptyState      = document.getElementById("hub-empty-state");

  // New Chat Sidebar & Analytics DOM
  Dom.chatSidebar        = document.getElementById("chat-sidebar");
  Dom.sidebarChatList    = document.getElementById("sidebar-chat-list");
  Dom.sidebarSearchInput = document.getElementById("sidebar-search-input");
  Dom.sidebarTotalCases  = document.getElementById("sidebar-total-cases");
  Dom.intelMapContainer  = document.getElementById("intel-map-container");
  Dom.intelMapCount      = document.getElementById("intel-map-count");
  Dom.activityCanvas     = document.getElementById("activity-chart-canvas");
  Dom.networkContainer   = document.getElementById("intel-network-container");
  Dom.networkSvg         = document.getElementById("network-graph-svg");
}

// ────────────────────────────────────────────────────────────────
// SVG Brand Icons & Platform Matrix (Pixel-Perfect Vectors)
// ────────────────────────────────────────────────────────────────
const PLATFORM_ICONS = {
  instagram: {
    color: "#E1306C",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#E1306C"/><path d="M12 7a5 5 0 100 10 5 5 0 000-10zm0 8a3 3 0 110-6 3 3 0 010 6zm5.5-8.5a1.2 1.2 0 11-2.4 0 1.2 1.2 0 012.4 0z" fill="#fff"/></svg>'
  },
  reddit: {
    color: "#FF4500",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><circle cx="12" cy="12" r="10" fill="#FF4500"/><path d="M19 12a1.5 1.5 0 00-2.5-1.1c-.8-.6-1.9-1-3.2-1l.7-3.1 2.2.5a1 1 0 10.9-1.2l-2.6-.6a.5.5 0 00-.6.4l-.8 3.8c-1.3 0-2.5.4-3.3 1A1.5 1.5 0 007 12c0 .6.3 1.1.8 1.3a3.5 3.5 0 000 1.4c0 2 2.2 3.6 5.2 3.6s5.2-1.6 5.2-3.6c0-.5-.1-1-.3-1.4.5-.2.9-.7.9-1.3z" fill="#fff"/></svg>'
  },
  imgur: {
    color: "#1BB76E",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#1BB76E"/><circle cx="12" cy="7.5" r="1.6" fill="#fff"/><rect x="10.4" y="10.5" width="3.2" height="7.5" rx="1.6" fill="#fff"/></svg>'
  },
  picsart: {
    color: "#FF3C85",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#FF3C85"/><path d="M12 5.5a4.8 4.8 0 00-4.8 4.8c0 2.2 1.5 4.1 3.5 4.6v3.6a1.5 1.5 0 103 0v-3.6A4.8 4.8 0 0012 5.5zm0 6.6a1.8 1.8 0 110-3.6 1.8 1.8 0 010 3.6z" fill="#fff"/></svg>'
  },
  nitrotype: {
    color: "#D62F3A",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#D62F3A"/><path d="M13.5 4L6 13h5l-1.5 7L18 10h-5l1.5-6z" fill="#fff"/></svg>'
  },
  gamejolt: {
    color: "#CCFF00",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#161616"/><path d="M7 5h10v3.2H9.2v2.8h5.6v3.2H9.2v4.8H7V5z" fill="#CCFF00"/></svg>'
  },
  minecraft: {
    color: "#62B47A",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#388E3C"/><rect x="4" y="4" width="16" height="5" fill="#4CAF50"/><rect x="4" y="9" width="16" height="11" fill="#795548"/><rect x="7" y="9" width="3" height="3" fill="#4CAF50"/><rect x="14" y="9" width="3" height="3" fill="#4CAF50"/></svg>'
  },
  github: {
    color: "#24292e",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><circle cx="12" cy="12" r="10" fill="#24292e"/><path fill-rule="evenodd" clip-rule="evenodd" d="M12 4a8 8 0 00-2.5 15.6c.4.1.5-.2.5-.4v-1.5c-2.2.5-2.7-1-2.7-1-.4-.9-.9-1.2-.9-1.2-.7-.5.1-.5.1-.5.8.1 1.2.8 1.2.8.7 1.2 1.9.9 2.4.7.1-.5.3-.9.5-1.1-1.8-.2-3.6-.9-3.6-4 0-.9.3-1.6.8-2.2-.1-.2-.4-1 .1-2.1 0 0 .7-.2 2.2.8a7.7 7.7 0 014 0c1.5-1 2.2-.8 2.2-.8.5 1.1.2 1.9.1 2.1.5.6.8 1.3.8 2.2 0 3.1-1.9 3.8-3.7 4 .3.3.6.8.6 1.6v2.4c0 .2.1.5.6.4A8 8 0 0012 4z" fill="#fff"/></svg>'
  },
  twitter: {
    color: "#000000",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#000"/><path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z" fill="#fff"/></svg>'
  },
  x: {
    color: "#000000",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#000"/><path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z" fill="#fff"/></svg>'
  },
  tiktok: {
    color: "#000000",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#000"/><path d="M16.5 8.2c-.8-.5-1.4-1.3-1.6-2.2H12.5v9.3a2.5 2.5 0 11-2.5-2.5c.3 0 .6.1.9.2v-2.6a5 5 0 104.1 4.9V10.7c1 .7 2.2 1.1 3.5 1.1V9.4c-.7 0-1.4-.4-2-.9z" fill="#fff"/></svg>'
  },
  youtube: {
    color: "#FF0000",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#FF0000"/><path d="M10 8.5v7l6-3.5-6-3.5z" fill="#fff"/></svg>'
  },
  snapchat: {
    color: "#FFFC00",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#FFFC00"/><path d="M12 6a3.5 3.5 0 00-3.5 3.5c0 .5.1.9.2 1.3-.8.2-1.4.6-1.4 1.2 0 .5.4.9 1 1.1-.1.3-.3.8-.3 1.4 0 .3.2.6.5.7.5.2 1.1.2 1.6.1.4.3 1.1.7 1.9.7s1.5-.4 1.9-.7c.5.1 1.1.1 1.6-.1.3-.1.5-.4.5-.7 0-.6-.2-1.1-.3-1.4.6-.2 1-.6 1-1.1 0-.6-.6-1-1.4-1.2.1-.4.2-.8.2-1.3A3.5 3.5 0 0012 6z" fill="#000"/></svg>'
  },
  spotify: {
    color: "#1DB954",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><circle cx="12" cy="12" r="10" fill="#1DB954"/><path d="M16.5 14.5a.6.6 0 01-.8.2c-2.3-1.4-5.2-1.7-8.6-.9a.6.6 0 01-.3-1.2c3.8-.9 7 .6 9.5 2.1.3.2.4.5.2.8zm1-2.4a.7.7 0 01-1 .2c-2.6-1.6-6.6-2.1-9.7-1.1a.8.8 0 11-.5-1.5c3.5-1.1 8-.6 11 1.3.4.3.5.7.2 1.1zm.1-2.6C14.5 7.6 9.3 7.4 6.3 8.3a.9.9 0 01-.6-1.7c3.5-1 9.3-.8 12.8 1.3a.9.9 0 01-.9 1.6z" fill="#fff"/></svg>'
  },
  whatsapp: {
    color: "#25D366",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><circle cx="12" cy="12" r="10" fill="#25D366"/><path d="M16.5 14.5c-.2-.1-1.3-.7-1.5-.7s-.3.1-.5.3-.6.7-.7.9-.2.2-.4.1a5.6 5.6 0 01-1.7-1 6.2 6.2 0 01-1.2-1.5c-.1-.2 0-.4.1-.5.1-.1.2-.3.3-.4.1-.1.1-.2.2-.3 0-.1 0-.3-.1-.4l-.6-1.5c-.2-.4-.4-.3-.5-.3h-.4a.9.9 0 00-.6.3 2.7 2.7 0 00-.8 2c0 1.2.9 2.4 1 2.6.2.2 1.8 2.8 4.4 3.9 2.2.9 2.7.7 3.2.7.5 0 1.6-.7 1.8-1.3.2-.6.2-1.2.1-1.3s-.2-.2-.4-.2z" fill="#fff"/></svg>'
  },
  linkedin: {
    color: "#0A66C2",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#0A66C2"/><path d="M7.5 9h-2V17h2V9zM6.5 6a1.2 1.2 0 100 2.4 1.2 1.2 0 000-2.4zm4 3h-2v8h2v-4.5c0-1.2.5-2 1.7-2 1.1 0 1.3 1 1.3 2.1V17h2v-5c0-2.3-1.2-3.4-2.8-3.4-1.3 0-2 .7-2.2 1.4V9z" fill="#fff"/></svg>'
  },
  telegram: {
    color: "#229ED9",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><circle cx="12" cy="12" r="10" fill="#229ED9"/><path d="M16.5 7.5L6.5 11.3c-.7.3-.7.7-.1.9l2.6.8 6-3.8c.3-.2.5-.1.3.1l-4.9 4.4v2.5c.3 0 .4-.1.6-.3l1.5-1.4 3 2.2c.6.3 1 .2 1.2-.5l2-9.4c.2-.8-.3-1.2-.9-.8z" fill="#fff"/></svg>'
  },
  twitch: {
    color: "#9146FF",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#9146FF"/><path d="M6 4h13v8l-4 4h-3l-2 2v-2H6V4zm2 2v8h2v-2h3l2-2V6H8zm7 2v3h-1.5V8H15zm-4 0v3H9.5V8H11z" fill="#fff"/></svg>'
  },
  discord: {
    color: "#5865F2",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#5865F2"/><path d="M16.8 7.3a11.2 11.2 0 00-2.8-.9.4.4 0 00-.4.2c-.1.3-.3.6-.4.9-1.1-.2-2.1-.2-3.2 0-.2-.3-.3-.6-.4-.9a.4.4 0 00-.4-.2 11.2 11.2 0 00-2.8.9.4.4 0 00-.2.3c-1.8 2.7-2.3 5.3-2 7.9a.4.4 0 00.2.3 11.3 11.3 0 003.4 1.7.4.4 0 00.4-.1c.3-.4.5-.8.7-1.3a.4.4 0 00-.2-.5 7.4 7.4 0 01-1.1-.5.4.4 0 010-.6c.1-.1.2-.1.3-.2a8.1 8.1 0 007 0c.1.1.2.1.3.2a.4.4 0 010 .6 7.4 7.4 0 01-1.1.5.4.4 0 00-.2.5c.2.5.5.9.7 1.3a.4.4 0 00.4.1 11.3 11.3 0 003.4-1.7.4.4 0 00.2-.3c.4-3-.5-5.6-2-7.9a.4.4 0 00-.2-.3zm-6.6 6.8c-.7 0-1.3-.7-1.3-1.5s.6-1.5 1.3-1.5c.8 0 1.4.7 1.3 1.5 0 .8-.6 1.5-1.3 1.5zm3.6 0c-.7 0-1.3-.7-1.3-1.5s.6-1.5 1.3-1.5c.8 0 1.4.7 1.3 1.5 0 .8-.5 1.5-1.3 1.5z" fill="#fff"/></svg>'
  },
  steam: {
    color: "#171a21",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#171a21"/><path d="M12 4a8 8 0 00-8 8c0 3.8 2.6 7 6.2 7.8l2.6-3.7a2.5 2.5 0 01-.3-.6l-3.3-1.4a3.5 3.5 0 114.7-4.7l3.8 1.6c.4-.2.8-.3 1.2-.3a3.5 3.5 0 11-3.5 3.5v-.3l-3.4-2.4a2.5 2.5 0 01-2 0l-2 1a2.5 2.5 0 102.2 1.4l2.4-3.5c.4.1.8.2 1.2.2a3.5 3.5 0 003.5-3.5A8 8 0 0012 4z" fill="#fff"/></svg>'
  },
  virustotal: {
    color: "#394EFF",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#394EFF"/><path d="M6 7l6 6-6 6h4l6-6-6-6H6zm8 0l3 3-3 3h3l3-3-3-3h-3z" fill="#fff"/></svg>'
  },
  pastebin: {
    color: "#02456C",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#02456C"/><path d="M7 6h7l3 3v9H7V6zm2 4h6v1H9v-1zm0 3h6v1H9v-1zm0 3h4v1H9v-1z" fill="#fff"/></svg>'
  },
  mastodon: {
    color: "#6364FF",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#6364FF"/><path d="M18.5 10.5c0-3.5-2.3-4.5-2.3-4.5-2.3-1-7.2-1-7.2-1s-4.9 0-7.2 1c0 0-2.3 1-2.3 4.5 0 .8-.1 2.3 0 3.7.2 2.5 1.6 4.9 4.3 5.3 2.1.3 3.9-.2 3.9-.2l-.1-1s-1.5.1-3.2-.2c-1.6-.3-1.8-1.5-1.9-2.2 0 0 1.5.4 3.9.5 1.8.1 3.5-.1 5.3-.3 2.3-.3 4.2-1.7 4.5-3.5.2-1.4.3-2.6.3-3.8zm-3.3 4.3h-1.8v-4.2c0-.9-.4-1.4-1.2-1.4-.9 0-1.3.6-1.3 1.7v2.2H9.2v-2.2c0-1.1-.4-1.7-1.3-1.7-.8 0-1.2.5-1.2 1.4v4.2H4.9v-4.4c0-1.2.3-2.1 1-2.7.7-.6 1.6-.9 2.7-.9 1.3 0 2.2.5 2.7 1.5.5-1 1.4-1.5 2.7-1.5 1.1 0 2 .3 2.7.9.7.6 1 1.5 1 2.7v4.4z" fill="#fff"/></svg>'
  },
  tumblr: {
    color: "#36465D",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#36465D"/><path d="M14.5 17.5c-1.2 0-2-.6-2-2.1v-4.4h3.5v-2.5h-3.5V5.5h-2.5c-.1 2.2-1.2 3.2-3 3.4v2.1h2v4.8c0 2.5 1.7 4.2 4.5 4.2 1.5 0 2.5-.4 3-.8l-.8-2.3c-.3.2-.7.4-1.2.4z" fill="#fff"/></svg>'
  },
  replit: {
    color: "#F26207",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#F26207"/><path d="M7 6h5v4H7V6zm5 4h5v4h-5v-4zm-5 4h5v4H7v-4z" fill="#fff"/></svg>'
  },
  codecademy: {
    color: "#3A10E5",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#3A10E5"/><path d="M9 7L5 12l4 5M15 7l4 5-4 5M13 6l-2 12" stroke="#fff" stroke-width="2" stroke-linecap="round"/></svg>'
  },
  fragment: {
    color: "#2AABEE",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#2AABEE"/><path d="M12 4l7 7-7 9-7-9 7-7zm0 2.8L7.6 11H12V6.8zm0 4.2h4.4L12 6.8V11zm0 2H7.9L12 17.2V13zm0 0v4.2l4.1-4.2H12z" fill="#fff"/></svg>'
  },
  polymarket: {
    color: "#2E5CFF",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#2E5CFF"/><path d="M12 4l7 4v8l-7 4-7-4V8l7-4zm0 2.3L7 9.8v4.4l5 2.9 5-2.9V9.8l-5-3.5z" fill="#fff"/></svg>'
  },
  hive: {
    color: "#E31337",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#E31337"/><path d="M7 6l4 6-4 6h2.5l4-6-4-6H7zm6 0l4 6-4 6h2.5l4-6-4-6H13z" fill="#fff"/></svg>'
  },
  pinterest: {
    color: "#E60023",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><circle cx="12" cy="12" r="10" fill="#E60023"/><path d="M12 6.5a5.5 5.5 0 00-2 10.6c0-.4.1-1.1.2-1.6l.8-3.4s-.2-.4-.2-1c0-1 .6-1.7 1.3-1.7.6 0 .9.5.9 1 0 .6-.4 1.6-.6 2.4-.2.7.4 1.3 1.1 1.3 1.3 0 2.3-1.4 2.3-3.4 0-1.8-1.3-3-3.1-3-2.1 0-3.3 1.6-3.3 3.2 0 .6.2 1.3.5 1.7.1.1.1.2 0 .4l-.2.8c0 .2-.1.2-.3.1-1.1-.5-1.8-2.1-1.8-3.4 0-2.8 2-5.3 5.8-5.3 3 0 5.4 2.2 5.4 5.1 0 3-1.9 5.5-4.5 5.5-.9 0-1.7-.5-2-.1l-.6 2.1c-.2.8-.8 1.8-1.2 2.4A5.5 5.5 0 0012 17.5a5.5 5.5 0 000-11z" fill="#fff"/></svg>'
  },
  freelancer: {
    color: "#007FED",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#007FED"/><path d="M6 7l6 3.5L18 7l-6 10L6 7z" fill="#fff"/></svg>'
  },
  office365: {
    color: "#00A4EF",
    svg: '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="#00A4EF"/><path d="M6 6h5v5H6V6zm7 0h5v5h-5V6zm-7 7h5v5H6v-5zm7 0h5v5h-5v-5z" fill="#fff"/></svg>'
  }
};

const _DEFAULT_SVG = '<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><circle cx="12" cy="12" r="10" stroke="#00ff66" stroke-width="2"/><path d="M12 7v5l3 3" stroke="#00ff66" stroke-width="2" stroke-linecap="round"/></svg>';

function getPlatformIcon(platform) {
  if (!platform) return { color: "#00ff66", svg: _DEFAULT_SVG };
  const raw = String(platform).trim();
  const norm = raw.toLowerCase().replace(/[^a-z0-9]/g, "");

  for (const [k, v] of Object.entries(PLATFORM_ICONS)) {
    if (norm === k || norm.includes(k) || k.includes(norm)) {
      return v;
    }
  }

  // Deterministic colorful monogram generator for any unlisted platform
  const PALETTE = [
    "#00ff66", "#00d9ff", "#ff3366", "#ffb800", "#9933ff",
    "#00b4d8", "#e056fd", "#f0932b", "#6ab04c", "#eb4d4b",
    "#22a6b3", "#be2edd", "#4834d4", "#0984e3", "#d63031"
  ];
  let hash = 0;
  for (let i = 0; i < norm.length; i++) {
    hash = norm.charCodeAt(i) + ((hash << 5) - hash);
  }
  const color = PALETTE[Math.abs(hash) % PALETTE.length];
  const words = raw.split(/[\s_\-]+/).filter(Boolean);
  let initials = "";
  if (words.length >= 2) {
    initials = (words[0][0] + words[1][0]).toUpperCase();
  } else {
    initials = raw.slice(0, 2).toUpperCase();
  }

  const svg = `<svg viewBox="0 0 24 24" width="24" height="24" fill="none"><rect width="24" height="24" rx="6" fill="${color}" fill-opacity="0.18" stroke="${color}" stroke-width="1.2"/><text x="12" y="16" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', monospace" font-size="10" font-weight="800" fill="${color}" text-anchor="middle">${escapeHtml(initials)}</text></svg>`;

  return { color, svg };
}

// Global discovered store for Recon Hub
const DiscoveredFootprint = new Map();

function updateReconHubTarget(val, type, conf = "ACTIVE") {
  if (Dom.hubTargetVal && val) Dom.hubTargetVal.textContent = val;
  if (Dom.hubTargetType && type) Dom.hubTargetType.textContent = type.toUpperCase();
  if (Dom.hubTargetConf) Dom.hubTargetConf.textContent = conf;
}

function updateReconHubEngineStatus(label) {
  if (Dom.hubEngineStatus) Dom.hubEngineStatus.textContent = label;
}

function updateReconHubTelemetry(activities) {
  if (!activities || !Array.isArray(activities)) return;
  for (const act of activities) {
    const label = (act.label || "").toLowerCase();
    const status = act.status || "idle";
    const badge = act.badge || status;

    let targetElId = null;
    if (label.includes("holehe") || label.includes("email")) targetElId = "tel-holehe-status";
    else if (label.includes("sherlock") || label.includes("handle") || label.includes("username")) targetElId = "tel-sherlock-status";
    else if (label.includes("toutatis") || label.includes("instagram")) targetElId = "tel-toutatis-status";
    else if (label.includes("dork") || label.includes("search") || label.includes("scrape")) targetElId = "tel-dorker-status";
    else if (label.includes("phoneinfoga") || label.includes("carrier") || label.includes("telecom")) targetElId = "tel-phoneinfoga-status";
    else if (label.includes("crosslinked") || label.includes("linkedin")) targetElId = "tel-crosslinked-status";

    if (targetElId) {
      const el = document.getElementById(targetElId);
      if (el) {
        el.className = "telemetry-status " + (status === "running" ? "active" : status === "complete" ? "hit" : "ready");
        el.textContent = badge.toUpperCase();
      }
    }
  }
}

function addDiscoveredAccount(platform, handle, url, badge = "CONFIRMED", isVariant = false) {
  if (!url || !platform) return;
  const key = `${platform.toLowerCase()}_${handle.toLowerCase()}`;
  if (DiscoveredFootprint.has(key)) return;

  DiscoveredFootprint.set(key, { platform, handle, url, badge, isVariant });
  renderReconHubFootprint();
}

function renderReconHubFootprint() {
  if (!Dom.hubDiscoveredGrid) return;

  const count = DiscoveredFootprint.size;
  if (Dom.hubFootprintCount) {
    Dom.hubFootprintCount.textContent = `${count} CONFIRMED`;
  }

  if (count === 0) return;

  // Remove empty state
  if (Dom.hubEmptyState && Dom.hubEmptyState.parentNode) {
    Dom.hubEmptyState.remove();
  }

  let html = "";
  for (const [_, item] of DiscoveredFootprint) {
    const iconMeta = getPlatformIcon(item.platform);
    const badgeClass = item.isVariant ? "variant" : "";
    html += `
      <a href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer" class="social-brand-card">
        <div class="social-card-left">
          <div class="social-card-icon">${iconMeta.svg}</div>
          <div class="social-card-info">
            <span class="social-card-platform">${escapeHtml(item.platform)}</span>
            <span class="social-card-handle">@${escapeHtml(item.handle)}</span>
          </div>
        </div>
        <div class="social-card-right">
          <span class="social-card-badge ${badgeClass}">${escapeHtml(item.badge)}</span>
          <span class="social-card-link-hint">Open &nearr;</span>
        </div>
      </a>
    `;
  }
  Dom.hubDiscoveredGrid.innerHTML = html;
}

function scanActivitiesForFootprint(activities) {
  if (!activities || !Array.isArray(activities)) return;
  for (const act of activities) {
    const text = (act.detail || "") + " " + (act.label || "");
    const linkMatches = text.matchAll(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g);
    for (const m of linkMatches) {
      const title = m[1];
      const url = m[2];
      let platform = "";
      for (const p of Object.keys(PLATFORM_ICONS)) {
        if (url.toLowerCase().includes(p)) {
          platform = p.charAt(0).toUpperCase() + p.slice(1);
          break;
        }
      }
      if (!platform) {
        try {
          const u = new URL(url);
          platform = u.hostname.replace("www.", "").split(".")[0];
          platform = platform.charAt(0).toUpperCase() + platform.slice(1);
        } catch (_) {}
      }
      if (platform && url) {
        let handle = title.replace(/@/g, "").split(" ")[0];
        if (!handle || handle.length > 25) handle = "target";
        addDiscoveredAccount(platform, handle, url, "CONFIRMED");
      }
    }
  }
}

function parseReportForFootprint(report) {
  if (!report) return;
  const text = (report.markdown || "") + " " + (report.evidence_summary || "");

  const cardRegex = /<a href="([^"]+)"[^>]*>[\s\S]*?<strong[^>]*>([^<]+)<\/strong>[\s\S]*?@([a-zA-Z0-9_.-]+)[\s\S]*?<\/a>/g;
  let match;
  while ((match = cardRegex.exec(text)) !== null) {
    const url = match[1];
    const platform = match[2].trim();
    const handle = match[3].trim();
    addDiscoveredAccount(platform, handle, url, "DIRECT MATCH");
  }

  const linkMatches = text.matchAll(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g);
  for (const m of linkMatches) {
    const title = m[1];
    const url = m[2];
    for (const p of Object.keys(PLATFORM_ICONS)) {
      if (url.toLowerCase().includes(p)) {
        const plat = p.charAt(0).toUpperCase() + p.slice(1);
        let handle = title.replace(/@/g, "").split(" ")[0];
        if (!handle || handle.length > 25) handle = "target";
        addDiscoveredAccount(plat, handle, url, "VERIFIED");
      }
    }
  }
}

// ────────────────────────────────────────────────────────────────
// Boot
// ────────────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
  initDom();
  initSidebar();
  loadConversationsList();
  wireComposer();
  wireAttach();
  autoGrowTextarea();
  setStatus("ready", "READY");
  initReconHubToggle();
  initArgusPreloader();
  initSentinelOwlBlink();

  // Check URL query for existing conversation parameter (?c=...)
  const urlParams = new URLSearchParams(window.location.search);
  const convParam = urlParams.get("c") || urlParams.get("conversation_id");
  if (convParam) {
    selectConversation(convParam);
  }
});

// ────────────────────────────────────────────────────────────────
// Composer wiring
// ────────────────────────────────────────────────────────────────
function wireComposer() {
  Dom.sendBtn.addEventListener("click", () => {
    if (State.inputLocked) {
      handleStop();
    } else {
      handleSend();
    }
  });

  Dom.textarea.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  });

  Dom.textarea.addEventListener("input", () => {
    if (!State.inputLocked) {
      Dom.sendBtn.disabled = Dom.textarea.value.trim() === "";
    }
  });

  if (Dom.stopBtn) {
    Dom.stopBtn.addEventListener("click", handleStop);
  }
}

function wireAttach() {
  if (!Dom.attachBtn || !Dom.fileInput) return;
  Dom.attachBtn.addEventListener("click", () => Dom.fileInput.click());
  Dom.fileInput.addEventListener("change", handleFileAttach);
}

function autoGrowTextarea() {
  Dom.textarea.addEventListener("input", () => {
    Dom.textarea.style.height = "22px";
    Dom.textarea.style.height = Math.min(Dom.textarea.scrollHeight, 140) + "px";
  });
}

// ────────────────────────────────────────────────────────────────
// Main send handler
// ────────────────────────────────────────────────────────────────
async function handleSend() {
  const text = Dom.textarea.value.trim();
  if (!text || State.inputLocked) return;

  // Hide welcome, show stream
  hideWelcome();

  // Render user bubble
  appendMessage("user", text);
  Dom.textarea.value = "";
  Dom.textarea.style.height = "22px";
  Dom.sendBtn.disabled = true;

  if (!State.conversationId) {
    await startConversation(text);
  } else {
    await continueConversation(text);
  }
}

// ────────────────────────────────────────────────────────────────
// API calls
// ────────────────────────────────────────────────────────────────
function beginRequestAbort() {
  if (State.abortController) {
    try { State.abortController.abort(); } catch (_) {}
  }
  State.userStopped = false;
  State.abortController = new AbortController();
  return State.abortController.signal;
}

async function startConversation(text) {
  State.lastTargetQuery = text;
  const signal = beginRequestAbort();
  lockInput("Analyzing clues…");

  const typingId = appendTyping();

  try {
    const res = await postJson("/api/chat/conversations", { initial_message: text }, { signal });
    if (State.userStopped) return;
    removeElement(typingId);

    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    if (State.userStopped) return;
    State.conversationId = data.conversation_id;
    try {
      window.history.replaceState(null, "", `/chat?c=${data.conversation_id}`);
      loadConversationsList();
    } catch (_) {}

    await handleServerResponse(data);
  } catch (err) {
    removeElement(typingId);
    if (err.name === "AbortError" || State.userStopped) return;
    appendErrorMessage("Failed to start investigation: " + err.message);
    unlockInput();
  }
}

async function continueConversation(text) {
  State.lastTargetQuery = text;
  const signal = beginRequestAbort();
  lockInput("Processing…");
  const typingId = appendTyping();

  try {
    const res = await postJson(
      `/api/chat/conversations/${State.conversationId}/messages`,
      { content: text },
      { signal }
    );
    if (State.userStopped) return;
    removeElement(typingId);

    if (res.status === 404) {
      State.conversationId = null;
      await startConversation(text);
      return;
    }

    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    if (State.userStopped) return;
    await handleServerResponse(data);
  } catch (err) {
    removeElement(typingId);
    if (err.name === "AbortError" || State.userStopped) return;
    appendErrorMessage("Error: " + err.message);
    unlockInput();
  }
}

let currentFindingTicker = null;

function appendFindingAnimation(targets) {
  const row = document.createElement("div");
  row.className = "message-row ai";
  const animId = "finding-" + Date.now();
  row.id = animId;

  const avatar = document.createElement("div");
  avatar.className = "message-avatar ai-avatar";
  avatar.textContent = "AR";

  let targetsHtml = "";
  targets.forEach(t => {
    const typeLabel = t.type.toUpperCase();
    targetsHtml += `
      <span class="finding-target-tag">
        <span class="finding-target-type">${escapeHtml(typeLabel)}:</span> ${escapeHtml(t.val)}
      </span>
    `;
  });

  const card = document.createElement("div");
  card.className = "recon-finding-card";
  card.innerHTML = `
    <div class="finding-header">
      <div class="finding-radar-box">
        <div class="radar-circle">
          <div class="radar-sweep"></div>
          <div class="radar-crosshair-x"></div>
          <div class="radar-crosshair-y"></div>
          <div class="radar-blip blip-1"></div>
          <div class="radar-blip blip-2"></div>
          <div class="radar-blip blip-3"></div>
        </div>
      </div>
      <div class="finding-meta-col">
        <div class="finding-title-row">
          <span class="finding-status-pulse">●</span>
          <span class="finding-title" id="${animId}-title">[ ACTIVE RECONNAISSANCE RADAR ENGAGED ]</span>
        </div>
        <div class="finding-targets-row">
          ${targetsHtml}
        </div>
        <div class="finding-telemetry-ticker" id="${animId}-ticker">
          Initializing 750+ social registries, Holehe email gateways &amp; telecom routing...
        </div>
      </div>
    </div>
    <div class="finding-progress-track">
      <div class="finding-progress-fill" id="${animId}-progress"></div>
    </div>
  `;

  row.appendChild(avatar);
  row.appendChild(card);
  Dom.stream.appendChild(row);
  scrollBottom();

  const tickerEl = document.getElementById(`${animId}-ticker`);
  const progressEl = document.getElementById(`${animId}-progress`);

  const tickerMessages = [
    "[PROBE] Pinging 750+ Social & Developer Registries for matching handles...",
    "[GATEWAY] Querying Holehe 120+ Email Gateways (Instagram, Google, Spotify, Microsoft)...",
    "[TELECOM] Querying Telecom HLR, Circle & Active WhatsApp Endpoint...",
    "[DORK] Scanning Public Search Dorks & Breach Paste Archives...",
    "[GRAPH] Cross-Referencing Multi-Hop Entity Identifiers & Identity Graph...",
    "[SYS] Synthesizing High-Density Verified Intelligence Dossier..."
  ];

  let tickIdx = 0;
  let pct = 15;
  if (progressEl) progressEl.style.width = "18%";

  if (currentFindingTicker) clearInterval(currentFindingTicker);
  currentFindingTicker = setInterval(() => {
    tickIdx = (tickIdx + 1) % tickerMessages.length;
    if (tickerEl) {
      tickerEl.style.opacity = "0.2";
      setTimeout(() => {
        if (tickerEl) {
          tickerEl.textContent = tickerMessages[tickIdx];
          tickerEl.style.opacity = "1";
        }
      }, 140);
    }
    pct = Math.min(pct + 10, 92);
    if (progressEl) progressEl.style.width = `${pct}%`;
  }, 850);

  return animId;
}

function completeFindingAnimation(animId) {
  if (currentFindingTicker) {
    clearInterval(currentFindingTicker);
    currentFindingTicker = null;
  }
  const titleEl = document.getElementById(`${animId}-title`);
  const tickerEl = document.getElementById(`${animId}-ticker`);
  const progressEl = document.getElementById(`${animId}-progress`);

  if (titleEl) {
    titleEl.textContent = "[ [OK] RECONNAISSANCE PROBES COMPLETE ]";
    titleEl.style.color = "var(--emerald)";
  }
  if (tickerEl) {
    tickerEl.textContent = "All target identifiers probed across registries. Concrete discoveries consolidated below.";
  }
  if (progressEl) {
    progressEl.style.width = "100%";
  }
}

async function approvePlan(approved) {
  if (!State.conversationId) return;

  const chosenDepth = State.selectedDepth || 1;

  if (!approved) {
    lockInput("Cancelling…");
    try {
      const res = await postJson(
        `/api/chat/conversations/${State.conversationId}/approve`,
        { approved: false, search_depth: chosenDepth }
      );
      if (res.ok) {
        const data = await res.json();
        await handleServerResponse(data);
      }
    } catch (_) {}
    unlockInput();
    return;
  }

  // 1. Gather all distinct targets for live display & scanning
  const allTargets = [];
  let cleanTarget = "";
  if (State.extractedClues && State.extractedClues.length > 0) {
    for (const c of State.extractedClues) {
      if (c.safe && c.type !== "domain") {
        allTargets.push({ type: c.type, val: c.value || c.masked });
        if (!cleanTarget && (c.type === "username" || c.type === "email" || c.type === "phone")) {
          cleanTarget = String(c.value || c.masked || "").replace(/^@/, "").trim();
        }
      }
    }
  }
  if (!cleanTarget) {
    cleanTarget = String(State.lastTargetQuery || "target").replace(/^@/, "").trim();
  }
  if (allTargets.length === 0) {
    allTargets.push({ type: "target", val: cleanTarget });
  }

  // 2. Launch Cyber Radar Finding Animation with active targets
  const findingAnimId = appendFindingAnimation(allTargets);

  // 3. Launch Inline Live Streaming Recon Matrix directly in Chat Stream
  launchInlineLiveScan(allTargets, chosenDepth);

  // 4. Post approval to backend agent loop (running background tools & Gemini synthesis)
  const signal = beginRequestAbort();
  lockInput(`Running Depth ${chosenDepth} Multi-Vector Investigation…`);

  try {
    const res = await postJson(
      `/api/chat/conversations/${State.conversationId}/approve`,
      { approved: true, search_depth: chosenDepth },
      { signal }
    );
    completeFindingAnimation(findingAnimId);
    if (State.userStopped) return;

    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    if (State.userStopped) return;
    await handleServerResponse(data);
  } catch (err) {
    completeFindingAnimation(findingAnimId);
    if (err.name === "AbortError" || State.userStopped) return;
    appendErrorMessage("Approval error: " + err.message);
    unlockInput();
  }
}

async function handleStop() {
  State.userStopped = true;
  if (State.activeFlightAudio) {
    try {
      State.activeFlightAudio.pause();
      State.activeFlightAudio.currentTime = 0;
    } catch (_) {}
    State.activeFlightAudio = null;
  }
  if (State.abortController) {
    try { State.abortController.abort(); } catch (_) {}
    State.abortController = null;
  }
  clearPoll();

  if (State.activeTypingId) {
    removeElement(State.activeTypingId);
    State.activeTypingId = null;
  }

  if (State.conversationId) {
    postJson(`/api/chat/conversations/${State.conversationId}/stop`, {}, { noAbort: true }).catch(() => {});
  }

  appendMessage("ai", "Stopped active prompt. Edit or send a new prompt anytime.");
  unlockInput();
  setStatus("ready", "STOPPED");
}

async function startPolling() {
  clearPoll();
  State.pollTimer = setInterval(pollProgress, State.pollInterval);
}

async function pollProgress() {
  if (!State.conversationId) return;
  try {
    const res = await fetch(`/api/chat/conversations/${State.conversationId}/status`);
    if (!res.ok) return;
    const data = await res.json();
    await handleServerResponse(data, true);
  } catch (_) {}
}

function clearPoll() {
  if (State.pollTimer) { clearInterval(State.pollTimer); State.pollTimer = null; }
}

// ────────────────────────────────────────────────────────────────
// Response router
// ────────────────────────────────────────────────────────────────
async function handleServerResponse(data, fromPoll = false) {
  // Clue extraction card & Recon Hub sync
  if (data.clues && data.clues.length > 0) {
    State.extractedClues = data.clues;
    const firstClue = data.clues[0];
    State.lastTargetQuery = firstClue.value || firstClue.masked || State.lastTargetQuery;
    if (!fromPoll) appendClueCard(data.clues, data.rejected_clues || []);
    updateReconHubTarget(firstClue.value || firstClue.masked, firstClue.type, "CONFIRMED");
    updateReconHubEngineStatus("PROBES ENGAGED");
  }
  if (data.extracted_clues && data.extracted_clues.length > 0) {
    State.extractedClues = data.extracted_clues;
  }

  // AI prose message
  if (data.message && !fromPoll) {
    appendMessage("ai", data.message);
  }

  // Interactive Media & Visual Forensics Card
  if (data.media_forensics) {
    const mfKey = `mf-${data.media_forensics.image_url || (data.media_forensics.exif && data.media_forensics.exif.Make) || 'media'}`;
    if (!State.renderedCardKeys.has(mfKey)) {
      State.renderedCardKeys.add(mfKey);
      appendMediaForensicsCard(data.media_forensics);
    }
  }

  // Social Graph Intelligence Card
  if (data.social_graph) {
    const sgKey = `sg-${data.social_graph.username || ''}-${data.social_graph.action || ''}-${(data.social_graph.accounts || []).length}`;
    if (!State.renderedCardKeys.has(sgKey)) {
      State.renderedCardKeys.add(sgKey);
      appendSocialGraphCard(data.social_graph);
    }
  }

  // Closest Friends & Inner Circle Card
  if (data.closest_friends && data.closest_friends.length > 0) {
    const cfKey = `cf-${data.closest_friends.map(f => f.username).join(',')}`;
    if (!State.renderedCardKeys.has(cfKey)) {
      State.renderedCardKeys.add(cfKey);
      appendClosestFriendsCard(data.closest_friends);
    }
  }

  // Chrono-Rhythm Activity Radar Card
  if (data.chrono_rhythm && data.chrono_rhythm.total_posts_analyzed > 0) {
    const crKey = `cr-${data.chrono_rhythm.total_posts_analyzed}-${data.chrono_rhythm.peak_active_window || ''}`;
    if (!State.renderedCardKeys.has(crKey)) {
      State.renderedCardKeys.add(crKey);
      appendChronoRhythmCard(data.chrono_rhythm);
    }
  }

  // Interest Profile Intelligence Card
  if (data.interest_profile) {
    const ipKey = `ip-${data.interest_profile.username || ''}-${(data.interest_profile.interests || []).length}`;
    if (!State.renderedCardKeys.has(ipKey)) {
      State.renderedCardKeys.add(ipKey);
      appendInterestCard(data.interest_profile);
    }
  }

  // Interactive Engagement Card (Tagged, Comments, Likes)
  if (data.engagement) {
    const tpCount = (data.engagement.tagged_posts || (data.engagement.ledger && data.engagement.ledger.tagged_posts) || []).length;
    const engKey = `eng-${data.engagement.username || ''}-${tpCount}-${(data.engagement.mined_comments || []).length}`;
    if (!State.renderedCardKeys.has(engKey)) {
      State.renderedCardKeys.add(engKey);
      appendEngagementCard(data.engagement);
    }
    if (data.engagement.network_graph) {
      renderNetworkGraph(data.engagement.network_graph);
    }
  }

  // Chrono-Location Timeline Card (Where & When + Multi-Engine Reverse Search)
  if (data.chrono_timeline) {
    const tKey = `chrono-${data.chrono_timeline.username || ''}-${(data.chrono_timeline.posts || []).length}`;
    if (!State.renderedCardKeys.has(tKey)) {
      State.renderedCardKeys.add(tKey);
      appendChronoTimelineCard(data.chrono_timeline);
    }
    if (data.chrono_timeline.map_markers && data.chrono_timeline.map_markers.length > 0) {
      renderLocationMap(data.chrono_timeline.map_markers, data.chrono_timeline.travel_routes || data.travel_routes);
    }
    if (data.chrono_timeline.activity_analytics) {
      renderActivityAnalytics(data.chrono_timeline.activity_analytics);
    }
    if (data.chrono_timeline.narrative || data.narrative) {
      renderNarrativeStory(data.chrono_timeline.narrative || data.narrative);
    }
  }

  // Multi-Platform Pivot Sweep Card & Tab
  if (data.platform_pivot) {
    renderPlatformPivot(data.platform_pivot);
  }

  // Instagram Password Recovery & Contact Telemetry
  if (data.recovery_telemetry) {
    const rKey = `rec-${data.recovery_telemetry.username || ''}-${data.recovery_telemetry.masked_email || ''}`;
    if (!State.renderedCardKeys.has(rKey)) {
      State.renderedCardKeys.add(rKey);
      appendRecoveryTelemetryCard(data.recovery_telemetry);
    }
    renderRecoveryTelemetryIntel(data.recovery_telemetry);
  }

  // AI Handle Mutation & Evolution
  if (data.handle_mutations) {
    const mKey = `mut-${data.handle_mutations.root_handle || ''}-${data.handle_mutations.match_count || 0}`;
    if (!State.renderedCardKeys.has(mKey)) {
      State.renderedCardKeys.add(mKey);
      appendHandleMutationCard(data.handle_mutations);
    }
  }

  // Facial Biometric Verification Dossier
  if (data.facial_biometrics) {
    const bKey = `bio-${data.facial_biometrics.target_username || ''}-${data.facial_biometrics.match_confidence || 0}`;
    if (!State.renderedCardKeys.has(bKey)) {
      State.renderedCardKeys.add(bKey);
      appendFacialBiometricCard(data.facial_biometrics);
    }
  }

  // Automatic Tab Switch (e.g. Map or Story requested by user)
  if (data.open_tab) {
    switchIntelTab(data.open_tab);
  }

  // Story Highlights & Lifestyle Dossier Card
  if (data.highlights) {
    const hKey = `hl-${data.highlights.username || ''}-${(data.highlights.highlights || []).length}-${(data.highlights.story_items || []).length}`;
    if (!State.renderedCardKeys.has(hKey)) {
      State.renderedCardKeys.add(hKey);
      appendStoryHighlightsCard(data.highlights);
    }
  }

  // Dynamic Follow-up Action Chips
  if (data.suggested_followups && data.suggested_followups.length > 0 && !fromPoll) {
    appendFollowupChips(data.suggested_followups);
  }

  // Osintgram Interactive Hub Card
  if (data.osintgram_hub && !fromPoll) {
    appendOsintgramHubCard(data.osintgram_hub);
  }

  // Plan approval card
  if (data.phase === "approval" && data.plan && !fromPoll) {
    appendPlanCard(data.plan);
    State.phase = "approval";
    unlockInput();
    return;
  }

  // Activity timeline & Recon Hub telemetry
  if (data.activity && data.activity.length > 0) {
    upsertActivityCard(data.activity);
    updateReconHubTelemetry(data.activity);
    scanActivitiesForFootprint(data.activity);
  }

  // Done
  if (data.phase === "done") {
    clearPoll();
    State.phase = "done";

    // Clean up live activity card so no spinning indicators persist
    const liveCard = document.getElementById("live-activity-card");
    if (liveCard) {
      liveCard.querySelectorAll(".activity-icon.running").forEach(el => {
        el.className = "activity-icon complete";
        el.innerHTML = "[OK]";
      });
      liveCard.querySelectorAll(".activity-badge").forEach(el => {
        if (el.textContent.trim().toLowerCase() === "running") {
          el.textContent = "SUCCESS";
          el.style = badgeStyle("complete");
        }
      });
    }

    if (data.report) {
      appendReportCard(data.report);
      parseReportForFootprint(data.report);
    } else if (data.message && fromPoll) {
      appendMessage("ai", data.message);
    }
    unlockInput();
    setStatus("ready", "COMPLETE");
    updateReconHubEngineStatus("DOSSIER READY");
    return;
  }

  // Error
  if (data.phase === "error") {
    clearPoll();
    appendErrorMessage(data.message || "An error occurred.");
    unlockInput();
    setStatus("warning", "ERROR");
    return;
  }

  // Running → start polling
  if (data.phase === "running") {
    State.phase = "running";
    setStatus("running", "INVESTIGATING…");
    if (!fromPoll) startPolling();
  }

  // Blocked / idle
  if (data.phase === "idle" || data.phase === "blocked") {
    clearPoll();
    unlockInput();
    setStatus("ready", "READY");
  }
}

// ────────────────────────────────────────────────────────────────
// File attachment (local-only EXIF/OCR hint)
// ────────────────────────────────────────────────────────────────
async function handleFileAttach(e) {
  const file = e.target.files[0];
  if (!file || !State.conversationId) {
    toast("Start an investigation first, then attach a file.", "info");
    e.target.value = "";
    return;
  }

  const allowedTypes = ["image/jpeg", "image/png", "image/webp", "image/gif", "application/pdf"];
  const maxBytes = 10 * 1024 * 1024;

  if (!allowedTypes.includes(file.type)) {
    toast("Unsupported file type. Attach images or PDFs only.", "error");
    e.target.value = "";
    return;
  }

  if (file.size > maxBytes) {
    toast("File too large (max 10 MB).", "error");
    e.target.value = "";
    return;
  }

  appendMessage("user", `[FILE ATTACHED] ${file.name} (${formatBytes(file.size)}) — local metadata analysis requested`);
  const signal = beginRequestAbort();
  lockInput("Analyzing file locally…");
  const typingId = appendTyping();

  try {
    const fd = new FormData();
    fd.append("file", file);
    const res = await fetch(`/api/chat/conversations/${State.conversationId}/attach`, {
      method: "POST",
      body: fd,
      signal,
    });
    removeElement(typingId);
    if (State.userStopped) return;

    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    if (State.userStopped) return;
    await handleServerResponse(data);
  } catch (err) {
    removeElement(typingId);
    if (err.name === "AbortError" || State.userStopped) {
      e.target.value = "";
      return;
    }
    appendErrorMessage("File analysis error: " + err.message);
    unlockInput();
  }

  e.target.value = "";
}

// ────────────────────────────────────────────────────────────────
// Export / Copy
// ────────────────────────────────────────────────────────────────
async function exportReport(format) {
  if (!State.conversationId) return;
  try {
    const res = await postJson(
      `/api/chat/conversations/${State.conversationId}/export`,
      { format }
    );
    if (!res.ok) throw new Error();
    const data = await res.json();

    if (format === "copy") {
      await navigator.clipboard.writeText(data.content || "");
      toast("[FULL DOSSIER COPIED TO CLIPBOARD]", "success");
    } else {
      downloadText(data.content, `osintgpt_report.${format === "json" ? "json" : "md"}`);
      toast("[REPORT DOWNLOADED]", "success");
    }
  } catch (_) {
    toast("[EXPORT FAILED]", "error");
  }
}

function downloadText(text, filename) {
  const blob = new Blob([text], { type: "text/plain" });
  const url  = URL.createObjectURL(blob);
  const a    = document.createElement("a");
  a.href = url; a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

// ────────────────────────────────────────────────────────────────
function fillExamplePrompt(text) {
  const ta = document.getElementById("composer-textarea");
  if (!ta) return;
  ta.value = text;
  ta.dispatchEvent(new Event("input"));
  ta.focus();
  try {
    ta.setSelectionRange(ta.value.length, ta.value.length);
  } catch (e) {}
}
window.fillExamplePrompt = fillExamplePrompt;

// DOM helpers — renderers (NO EMOJIS)
// ────────────────────────────────────────────────────────────────
function appendMessage(role, text) {
  const isAI = role === "ai";
  const row  = document.createElement("div");
  row.className = `message-row ${role}`;

  const avatar = document.createElement("div");
  avatar.className = `message-avatar ${isAI ? "ai-avatar" : "user-avatar"}`;
  if (isAI) {
    avatar.innerHTML = `<img src="/static/img/argus-owl-icon.png" alt="AR" style="width:100%;height:100%;object-fit:cover;border-radius:4px;">`;
  } else {
    avatar.textContent = "YOU";
  }

  const bubble = document.createElement("div");
  bubble.className = "message-bubble";
  bubble.innerHTML = renderMarkdown(text);

  // If this is an AI message providing an operational briefing or initial greeting, attach quick dispatch action chips
  const lowerText = (text || "").toLowerCase();
  const isBriefingOrGreeting = isAI && (
    lowerText.includes("argus recon core") ||
    lowerText.includes("system online") ||
    lowerText.includes("operational surveillance vectors") ||
    lowerText.includes("operational reconnaissance vectors") ||
    lowerText.includes("reconnaissance vectors") ||
    lowerText.includes("investigation buddy") ||
    lowerText.includes("what's on your radar") ||
    lowerText.includes("kya kar sakte") ||
    lowerText.includes("haan bhai") ||
    lowerText.includes("batao, kis par")
  );

  if (isBriefingOrGreeting) {
    const tray = document.createElement("div");
    tray.className = "tactical-launchpad-tray";
    tray.innerHTML = `
      <div class="tray-title">// TACTICAL CAPABILITY DISPATCH:</div>
      <div class="tray-chips-grid">
        <button type="button" class="tactical-chip" onclick="fillExamplePrompt('Investigate Instagram account @')">
          <span class="chip-accent">[ ⌖ ]</span> Deep Scan Instagram Handle
        </button>
        <button type="button" class="tactical-chip" onclick="fillExamplePrompt('Extract metadata and reverse search avatar for ')">
          <span class="chip-accent">[ ⌖ ]</span> Avatar &amp; Image Forensics
        </button>
        <button type="button" class="tactical-chip" onclick="fillExamplePrompt('Probe Holehe 120+ email gateways for ')">
          <span class="chip-accent">[ ⌖ ]</span> Holehe 120+ Email Gateways
        </button>
        <button type="button" class="tactical-chip" onclick="fillExamplePrompt('Trace phone number carrier and WhatsApp for +91-')">
          <span class="chip-accent">[ ⌖ ]</span> Telecom &amp; Phone Trace
        </button>
        <button type="button" class="tactical-chip" onclick="fillExamplePrompt('Enumerate subdomains and DNS records for ')">
          <span class="chip-accent">[ ⌖ ]</span> Domain &amp; Attack Surface
        </button>
        <button type="button" class="tactical-chip" onclick="fillExamplePrompt('Mutate handle and probe username variants for @')">
          <span class="chip-accent">[ ⌖ ]</span> Handle Mutation Matrix
        </button>
      </div>
    `;
    bubble.appendChild(tray);
  }

  row.appendChild(avatar);
  row.appendChild(bubble);
  Dom.stream.appendChild(row);
  scrollBottom();
  return row;
}

function appendTyping() {
  const id  = "typing-" + Date.now();
  State.activeTypingId = id;
  const row = document.createElement("div");
  row.className = "message-row ai";
  row.id = id;

  const avatar = document.createElement("div");
  avatar.className = "message-avatar ai-avatar";
  avatar.innerHTML = `<img src="/static/img/argus-owl-icon.png" alt="AR" style="width:100%;height:100%;object-fit:cover;border-radius:4px;">`;

  const phases = [
    "INITIALIZING TACTICAL RECON MATRIX...",
    "PARSING TARGET SELECTORS & ENTITIES...",
    "ORCHESTRATING MULTI-SOURCE OSINT PROBES...",
    "CORRELATING PLATFORM & BREACH TELEMETRY...",
    "SYNTHESIZING EVIDENCE-BACKED DOSSIER..."
  ];
  let phaseIndex = 0;
  const startedAt = performance.now();

  const card = document.createElement("div");
  card.className = "og-thinking-card argus-drone-thinking-card";
  card.innerHTML = `
    <div class="drone-flight-viewport">
      <div class="drone-crosshair tl">⌖</div>
      <div class="drone-crosshair tr">⌖</div>
      <div class="drone-crosshair bl">⌖</div>
      <div class="drone-crosshair br">⌖</div>
      <div class="drone-grid-radar"></div>
      <div class="drone-owl-glider" id="${id}-glider">
        <img src="/static/img/argus-flying-flapping-owl.webp" alt="Argus Recon Flight" class="flapping-owl-drone">
        <div class="drone-pulse-radar"></div>
      </div>
      <div class="drone-telemetry-overlay">
        <span class="drone-freq-tag">FREQ: 915.00 MHz</span>
        <span class="drone-status-tag">[RECON EN-ROUTE]</span>
      </div>
    </div>
    <div class="thinking-bottom-console">
      <div class="thinking-callsign-row">
        <span class="thinking-callsign">ARGUS RECON CORE &gt;&gt;</span>
        <span class="thinking-phase-text" id="${id}-phase">${phases[0]}</span>
      </div>
      <div class="thinking-right-meta">
        <span class="thinking-timer" id="${id}-timer">0.0s</span>
        <button type="button" class="thinking-stop-btn" title="Abort scan" aria-label="Abort scan" onclick="handleStop()">
          <svg viewBox="0 0 24 24" width="8" height="8" fill="currentColor" aria-hidden="true"><rect x="4" y="4" width="16" height="16" rx="2"/></svg>
          <span>ABORT</span>
        </button>
      </div>
    </div>
  `;

  row.appendChild(avatar);
  row.appendChild(card);
  Dom.stream.appendChild(row);

  // GSAP Flight Mechanics for Argus Owl
  const gliderEl = card.querySelector(`#${id}-glider`);
  if (window.gsap && gliderEl) {
    gsap.timeline({ repeat: -1, yoyo: true })
      .to(gliderEl, {
        x: 45,
        y: -6,
        rotation: 3,
        duration: 2.0,
        ease: "sine.inOut"
      })
      .to(gliderEl, {
        x: -45,
        y: 5,
        rotation: -3,
        duration: 2.2,
        ease: "sine.inOut"
      });
  }
  scrollBottom();

  const timerEl = card.querySelector(`#${id}-timer`);
  const phaseEl = card.querySelector(`#${id}-phase`);

  const timerInterval = setInterval(() => {
    if (!timerEl || !document.body.contains(row)) return;
    const elapsed = ((performance.now() - startedAt) / 1000).toFixed(1);
    timerEl.textContent = `${elapsed}s`;
  }, 100);

  const phaseInterval = setInterval(() => {
    if (!phaseEl || !document.body.contains(row)) return;
    phaseIndex = (phaseIndex + 1) % phases.length;
    phaseEl.classList.add("swap");
    setTimeout(() => {
      if (!phaseEl || !document.body.contains(row)) return;
      phaseEl.innerHTML = `<span>${phases[phaseIndex]}</span>`;
      phaseEl.classList.remove("swap");
    }, 150);
  }, 1800);

  row._cleanupThinking = () => {
    clearInterval(timerInterval);
    clearInterval(phaseInterval);
    if (State.activeFlightAudio) {
      try {
        State.activeFlightAudio.pause();
        State.activeFlightAudio.currentTime = 0;
      } catch (_) {}
      State.activeFlightAudio = null;
    }
    if (State.activeTypingId === id) {
      State.activeTypingId = null;
    }
  };

  // Play subtle tactical flight sound while thinking drone is active
  try {
    if (State.activeFlightAudio) {
      try { State.activeFlightAudio.pause(); } catch (_) {}
    }
    const flightSfx = new Audio("/static/audio/argus-flight-sfx.mp3");
    flightSfx.loop = true;
    flightSfx.volume = 0.45;
    flightSfx.play().catch(() => {});
    State.activeFlightAudio = flightSfx;
  } catch (err) {
    console.debug("Audio play caught:", err);
  }

  return id;
}

function appendErrorMessage(text) {
  const row = document.createElement("div");
  row.className = "message-row ai";

  const avatar = document.createElement("div");
  avatar.className = "message-avatar ai-avatar";
  avatar.textContent = "AR";

  const bubble = document.createElement("div");
  bubble.className = "message-bubble";
  bubble.style.borderColor = "rgba(255,51,85,0.4)";
  bubble.innerHTML = `<span style="color:var(--red)">[ERROR]</span> ${escapeHtml(text)}`;

  row.appendChild(avatar);
  row.appendChild(bubble);
  Dom.stream.appendChild(row);
  scrollBottom();
}

function appendClueCard(clues, rejected) {
  const row = document.createElement("div");
  row.className = "message-row ai";

  const avatar = document.createElement("div");
  avatar.className = "message-avatar ai-avatar";
  avatar.textContent = "AR";

  const card = document.createElement("div");
  card.className = "clue-card";

  let html = `<div class="clue-card-title">[ TARGET CLUES IDENTIFIED ]</div>`;
  for (const c of clues) {
    const masked = c.masked || c.value;
    html += `
      <div class="clue-item">
        <span class="clue-type">${escapeHtml(c.type)}</span>
        <span class="clue-value">${escapeHtml(masked)}</span>
      </div>`;
  }
  if (rejected.length > 0) {
    html += `<div class="clue-rejected">[PROTECTED] ${rejected.length} input(s) withheld — private credentials detected.</div>`;
  }

  card.innerHTML = html;
  row.appendChild(avatar);
  row.appendChild(card);
  Dom.stream.appendChild(row);
  scrollBottom();
}

function appendPlanCard(plan) {
  const row = document.createElement("div");
  row.className = "message-row ai";

  const avatar = document.createElement("div");
  avatar.className = "message-avatar ai-avatar";
  avatar.textContent = "AR";

  const card = document.createElement("div");
  card.className = "plan-card";

  let stepsHtml = "";
  const steps = plan.steps || [];
  steps.forEach((s, i) => {
    stepsHtml += `
      <div class="plan-step">
        <div class="plan-step-num">${i + 1}</div>
        <div class="plan-step-desc">${escapeHtml(s.description || s)}</div>
      </div>`;
  });

  // Default depth is 1
  State.selectedDepth = 1;
  State.selectedScope = "all";

  card.innerHTML = `
    <div class="plan-header">
      <div class="plan-title">[ AUTOMATED RECONNAISSANCE PLAN ]</div>
    </div>
    ${stepsHtml}

    <!-- Investigation Depth & Parameter Selection -->
    <div class="plan-config-box">
      <div class="plan-config-label">
        <span>[ 1. SELECT SEARCH RECURSION DEPTH ]</span>
        <span style="color:var(--emerald);font-weight:700">// REQUIRED PARAMETER</span>
      </div>
      <div class="depth-selection-grid">
        <label class="depth-card-label active" id="depth-card-1" onclick="selectSearchDepth(1)">
          <input type="radio" name="plan_depth_radio" value="1" checked style="display:none">
          <span class="depth-badge-title">DEPTH 1: FAST</span>
          <span class="depth-badge-desc">750+ direct registries, sub-second probe across all platforms</span>
        </label>
        <label class="depth-card-label" id="depth-card-2" onclick="selectSearchDepth(2)">
          <input type="radio" name="plan_depth_radio" value="2" style="display:none">
          <span class="depth-badge-title">DEPTH 2: DEEP</span>
          <span class="depth-badge-desc">Direct hits + former handles &amp; bio cross-linked aliases</span>
        </label>
        <label class="depth-card-label" id="depth-card-3" onclick="selectSearchDepth(3)">
          <input type="radio" name="plan_depth_radio" value="3" style="display:none">
          <span class="depth-badge-title">DEPTH 3: EXTENDED</span>
          <span class="depth-badge-desc">Username mutations, prefix/suffix patterns &amp; mirrors</span>
        </label>
        <label class="depth-card-label" id="depth-card-4" onclick="selectSearchDepth(4)">
          <input type="radio" name="plan_depth_radio" value="4" style="display:none">
          <span class="depth-badge-title">DEPTH 4: FULL GRAPH</span>
          <span class="depth-badge-desc">Recursive multi-hop correlation across all 12 taxonomy clusters</span>
        </label>
      </div>

      <div class="plan-config-label" style="margin-top:0.6rem">
        <span>[ 2. TAXONOMY SCOPE FILTER ]</span>
        <span style="color:var(--cyan);font-weight:600">// TARGET DOMAINS</span>
      </div>
      <div class="scope-chips-row">
        <button type="button" class="scope-chip selected" onclick="toggleScopeChip(this, 'all')">All Registries (750+)</button>
        <button type="button" class="scope-chip" onclick="toggleScopeChip(this, 'major_social')">Major Social</button>
        <button type="button" class="scope-chip" onclick="toggleScopeChip(this, 'tech_dev')">Dev &amp; Tech</button>
        <button type="button" class="scope-chip" onclick="toggleScopeChip(this, 'gaming')">Gaming &amp; Virtual</button>
        <button type="button" class="scope-chip" onclick="toggleScopeChip(this, 'creative_art')">Creative &amp; Art</button>
        <button type="button" class="scope-chip" onclick="toggleScopeChip(this, 'web3_crypto')">Web3 &amp; Crypto</button>
      </div>
    </div>

    <div class="plan-safety-note">[PROTOCOL] Queries 750+ public registries, password recovery gateways, and live open indexes. Zero credentials required.</div>
    <div class="plan-actions">
      <button class="btn btn-outline btn-sm" onclick="approvePlan(false)">[ ABORT ]</button>
      <button class="btn btn-primary btn-sm" onclick="approvePlan(true)">[ APPROVE &amp; LAUNCH PROBES &gt; ]</button>
    </div>`;

  row.appendChild(avatar);
  row.appendChild(card);
  Dom.stream.appendChild(row);
  scrollBottom();
}

function selectSearchDepth(depth) {
  State.selectedDepth = parseInt(depth, 10) || 1;
  for (let i = 1; i <= 4; i++) {
    const el = document.getElementById(`depth-card-${i}`);
    if (el) {
      if (i === State.selectedDepth) {
        el.classList.add("active");
        const radio = el.querySelector("input");
        if (radio) radio.checked = true;
      } else {
        el.classList.remove("active");
      }
    }
  }
}

function toggleScopeChip(btn, scope) {
  State.selectedScope = scope;
  document.querySelectorAll(".scope-chip").forEach(b => b.classList.remove("selected"));
  btn.classList.add("selected");
  filterDiscoveredGrid(scope);
}

function filterDiscoveredGrid(scope) {
  const cards = document.querySelectorAll(".platform-stream-card");
  cards.forEach(card => {
    if (scope === "all" || !scope) {
      card.style.display = "";
    } else {
      const cat = (card.dataset.category || "").toLowerCase();
      card.style.display = (cat === scope.toLowerCase()) ? "" : "none";
    }
  });
}

function triggerHopSearch(handle) {
  if (!handle) return;
  const clean = String(handle).replace(/^@/, "").trim();
  Dom.textarea.value = `Investigate handle @${clean} with Deep Search`;
  Dom.textarea.focus();
  Dom.sendBtn.disabled = false;
  handleSend();
}

function launchInlineLiveScan(targetsArg, depth = 1) {
  // Normalize targetsArg: accept either an array of {type, val} or a single string
  let targets = [];
  if (Array.isArray(targetsArg)) {
    targets = targetsArg.filter(t => t && t.val);
  } else if (typeof targetsArg === "string" && targetsArg.trim()) {
    targets = [{ type: "auto", val: targetsArg.trim() }];
  }
  if (targets.length === 0) {
    targets = [{ type: "username", val: String(State.lastTargetQuery || "target").replace(/^@/, "").trim() }];
  }

  // Deduplicate targets by type + val
  const uniqueTargets = [];
  const seenTargets = new Set();
  for (const t of targets) {
    const key = `${t.type}:${t.val.toLowerCase().trim()}`;
    if (!seenTargets.has(key)) {
      seenTargets.add(key);
      uniqueTargets.push(t);
    }
  }
  targets = uniqueTargets;

  let currentTargetIndex = 0;
  let currentTarget = targets[0];

  const row = document.createElement("div");
  row.className = "message-row ai";

  const avatar = document.createElement("div");
  avatar.className = "message-avatar ai-avatar";
  avatar.textContent = "AR";

  const scannerId = "scanner-" + Date.now();
  const card = document.createElement("div");
  card.className = "inline-scanner-card";
  card.id = scannerId;

  function getTitleForTarget(t) {
    if (t.type === "phone") return `[ LIVE TELECOM MATRIX: ${escapeHtml(t.val)} ]`;
    if (t.type === "email") return `[ LIVE EMAIL RECON MATRIX: ${escapeHtml(t.val)} ]`;
    return `[ LIVE STREAMING RECON MATRIX: @${escapeHtml(String(t.val || '').replace(/^@/, ''))} ]`;
  }

  // Render selector switcher tabs if multiple targets exist
  let switcherTabsHtml = "";
  if (targets.length > 1) {
    let tabsBtns = "";
    targets.forEach((t, idx) => {
      const icon = t.type === "phone" ? "[PHONE]" : (t.type === "email" ? "[EMAIL]" : "[TARGET]");
      const activeClass = idx === 0 ? "active" : "";
      tabsBtns += `
        <button class="scanner-target-tab ${activeClass}" id="${scannerId}-tab-${idx}" data-idx="${idx}" style="font-size:0.75rem;padding:0.35rem 0.75rem;background:${idx === 0 ? 'var(--emerald)22' : 'var(--bg-elevated)'};border:1px solid ${idx === 0 ? 'var(--emerald)' : 'var(--border-color)'};border-radius:4px;color:${idx === 0 ? 'var(--emerald)' : 'var(--text-primary)'};cursor:pointer;display:inline-flex;align-items:center;gap:0.4rem;transition:all 0.15s ease;">
          <span>${icon}</span>
          <span style="font-weight:700">${escapeHtml(t.type.toUpperCase())}:</span>
          <span>${escapeHtml(t.val)}</span>
          <span id="${scannerId}-tab-status-${idx}" style="font-size:0.65rem;padding:0.1rem 0.35rem;border-radius:3px;background:rgba(255,255,255,0.08);color:var(--text-muted);">${idx === 0 ? 'SCANNING…' : 'QUEUED'}</span>
        </button>
      `;
    });
    switcherTabsHtml = `
      <div class="scanner-tabs-row" style="display:flex;gap:0.5rem;flex-wrap:wrap;padding:0.55rem 0.85rem;border-bottom:1px solid var(--border-color);background:rgba(0,0,0,0.18);">
        <div style="font-size:0.68rem;font-weight:700;color:var(--text-muted);letter-spacing:0.05em;display:flex;align-items:center;margin-right:0.3rem;">TARGET VECTORS:</div>
        ${tabsBtns}
      </div>
    `;
  }

  card.innerHTML = `
    <div class="scanner-live-header">
      <div class="scanner-title-block">
        <span class="status-dot"></span>
        <span class="scanner-title-text" id="${scannerId}-title">${getTitleForTarget(currentTarget)}</span>
      </div>
      <div class="scanner-stat-chip">
        <span>VECTORS:</span>
        <span class="scanner-stat-val" id="${scannerId}-vector-progress">1 / ${targets.length} ACTIVE</span>
      </div>
    </div>

    ${switcherTabsHtml}

    <!-- Live Telemetry Stats Bar -->
    <div class="scanner-stats-bar">
      <div class="scanner-stat-chip">
        <span>TOTAL PROBED:</span>
        <span class="scanner-stat-val" id="${scannerId}-scanned">0</span>
        <span style="color:var(--text-muted)">registries</span>
      </div>
      <div class="scanner-stat-chip">
        <span>VERIFIED HITS:</span>
        <span class="scanner-stat-val" id="${scannerId}-hits" style="color:var(--emerald);font-weight:700">0 CONFIRMED</span>
      </div>
      <div class="scanner-stat-chip">
        <span>MODE:</span>
        <span class="scanner-stat-val" id="${scannerId}-rate" style="color:#00e5ff">MULTI-VECTOR AUTO-CHAIN</span>
      </div>
    </div>

    <!-- Animated Progress Bar -->
    <div class="scanner-progress-track">
      <div class="scanner-progress-fill" id="${scannerId}-progress"></div>
    </div>

    <div class="scanner-status-log" id="${scannerId}-log">
      Auto-initiating multi-vector reconnaissance across ${targets.length} targets…
    </div>

    <!-- Discovered Profiles Grid with Authentic SVG Brand Icons -->
    <div class="inline-discovered-grid" id="${scannerId}-grid">
      <!-- Live streaming profile cards append here -->
    </div>
  `;

  row.appendChild(avatar);
  row.appendChild(card);
  Dom.stream.appendChild(row);
  scrollBottom();

  const titleEl = document.getElementById(`${scannerId}-title`);
  const vectorProgressEl = document.getElementById(`${scannerId}-vector-progress`);
  const scannedEl = document.getElementById(`${scannerId}-scanned`);
  const hitsEl = document.getElementById(`${scannerId}-hits`);
  const progressEl = document.getElementById(`${scannerId}-progress`);
  const logEl = document.getElementById(`${scannerId}-log`);
  const gridEl = document.getElementById(`${scannerId}-grid`);

  let currentSource = null;
  let cumulativeScanned = 0;
  let cumulativeHits = 0;
  const discoveredMap = new Set();

  function updateTabStyles(activeIdx) {
    targets.forEach((_, j) => {
      const b = document.getElementById(`${scannerId}-tab-${j}`);
      if (b) {
        b.style.background = j === activeIdx ? "var(--emerald)22" : "var(--bg-elevated)";
        b.style.borderColor = j === activeIdx ? "var(--emerald)" : "var(--border-color)";
        b.style.color = j === activeIdx ? "var(--emerald)" : "var(--text-primary)";
      }
    });
  }

  function runStreamForTarget(idx) {
    if (idx >= targets.length) {
      if (progressEl) progressEl.style.width = "100%";
      if (logEl) {
        logEl.innerHTML = `<span style="color:var(--emerald);font-weight:700">[[OK] ALL ${targets.length} TARGET VECTORS SCANNED]</span> Total ${cumulativeHits} verified endpoint(s) mapped across ${cumulativeScanned} registries.`;
      }
      if (vectorProgressEl) vectorProgressEl.textContent = `${targets.length} / ${targets.length} COMPLETE`;
      updateReconHubEngineStatus("SCAN COMPLETE");
      return;
    }

    currentTargetIndex = idx;
    const target = targets[idx];

    if (currentSource) {
      currentSource.close();
      currentSource = null;
    }

    updateTabStyles(idx);
    const tabStatus = document.getElementById(`${scannerId}-tab-status-${idx}`);
    if (tabStatus) {
      tabStatus.textContent = "SCANNING…";
      tabStatus.style.color = "var(--emerald)";
    }

    if (titleEl) titleEl.textContent = getTitleForTarget(target);
    if (vectorProgressEl) vectorProgressEl.textContent = `${idx + 1} / ${targets.length} ACTIVE`;
    if (logEl) logEl.textContent = `Connecting to ${target.type.toUpperCase()} reconnaissance stream for ${target.val}…`;

    // Append a distinct visual separator in the grid for this target
    if (gridEl) {
      const targetHeader = document.createElement("div");
      targetHeader.style.gridColumn = "1 / -1";
      targetHeader.style.padding = "0.45rem 0.75rem";
      targetHeader.style.marginTop = idx > 0 ? "0.75rem" : "0.2rem";
      targetHeader.style.marginBottom = "0.4rem";
      targetHeader.style.borderRadius = "4px";
      targetHeader.style.background = "rgba(0, 255, 102, 0.06)";
      targetHeader.style.borderLeft = "3px solid var(--emerald)";
      targetHeader.style.fontSize = "0.75rem";
      targetHeader.style.fontWeight = "700";
      targetHeader.style.fontFamily = "var(--font-mono)";
      targetHeader.style.color = "var(--emerald)";
      const icon = target.type === "phone" ? "[PHONE]" : (target.type === "email" ? "[EMAIL]" : "[TARGET]");
      targetHeader.innerHTML = `${icon} TARGET VECTOR [${target.type.toUpperCase()}]: ${escapeHtml(target.val)}`;
      gridEl.appendChild(targetHeader);
    }

    const tVal = String(target.val || "").trim();
    const cleanVal = target.type === "username" ? tVal.replace(/^@/, "").trim() : tVal;
    const url = `/api/scan/stream?query=${encodeURIComponent(cleanVal)}&depth=${depth}&mode=${encodeURIComponent(target.type)}`;
    currentSource = new EventSource(url);

    let targetHits = 0;

    currentSource.onmessage = (e) => {
      try {
        const data = JSON.parse(e.data);

        if (data.type === "start") {
          if (logEl) logEl.textContent = `Probing ${data.total_platforms || 'platforms'} gateways for ${target.type}: "${cleanVal}"...`;
        } else if (data.type === "platform") {
          cumulativeScanned++;
          if (scannedEl) scannedEl.textContent = cumulativeScanned;
          if (logEl) logEl.textContent = `Testing [${data.category || 'gateway'}]: ${data.label} (${data.timing_ms || 100}ms)...`;
        } else if (data.type === "profile") {
          const prof = data.profile;
          if (!prof) return;

          const cardKey = `${target.type}:${(prof.platform_id || prof.platform_label || "").toLowerCase()}`;
          if (discoveredMap.has(cardKey)) return;
          discoveredMap.add(cardKey);

          targetHits++;
          cumulativeHits++;
          if (hitsEl) hitsEl.textContent = `${cumulativeHits} CONFIRMED`;

          const iconMeta = getPlatformIcon(prof.platform_id || prof.platform_label);
          const cardEl = document.createElement("div");
          cardEl.className = "platform-stream-card";
          cardEl.dataset.category = prof.category || "misc";

          const badgeText = target.type === "phone" ? "TELECOM LINK" : (target.type === "email" ? "REGISTERED GATEWAY" : "CONFIRMED PROFILE");
          const accentColor = prof.accent_color || iconMeta.color || "#00ff66";

          let bioHtml = "";
          if (prof.bio) {
            bioHtml = `<div class="scan-card-bio">${escapeHtml(prof.bio.slice(0, 160))}</div>`;
          }

          let followersHtml = "";
          if (prof.followers_count) {
            followersHtml = `<span style="font-size:0.68rem;color:var(--text-secondary);font-family:var(--font-mono)">${prof.followers_count.toLocaleString()} followers</span>`;
          }

          const handleDisplay = target.type === "username" ? `@${escapeHtml(prof.display_name || cleanVal)}` : escapeHtml(prof.display_name || cleanVal);

          cardEl.innerHTML = `
            <div class="scan-card-head">
              <div class="scan-card-left">
                <div class="scan-card-brand-icon" style="background:${accentColor}18;border:1px solid ${accentColor}40">
                  ${iconMeta.svg}
                </div>
                <div class="scan-card-meta">
                  <span class="scan-card-name">${escapeHtml(prof.platform_label || prof.platform_id)}</span>
                  <span class="scan-card-handle">${handleDisplay}</span>
                </div>
              </div>
              <span class="scan-card-category-badge" style="background:${accentColor}25;color:${accentColor};border:1px solid ${accentColor}50">
                ${escapeHtml(badgeText)}
              </span>
            </div>

            ${bioHtml}

            <div class="scan-card-actions">
              <a href="${escapeHtml(prof.url)}" target="_blank" rel="noopener noreferrer" class="scan-btn-open">
                [ ↗ OPEN DIRECT ]
              </a>
              ${followersHtml}
              <button class="scan-btn-deep" onclick="triggerHopSearch('${escapeHtml(prof.display_name || cleanVal)}')">
                [ [PIVOT]: ${escapeHtml(prof.display_name || cleanVal)} ]
              </button>
            </div>
          `;

          if (gridEl) {
            gridEl.appendChild(cardEl);
            scrollBottom();
          }

          addDiscoveredAccount(
            prof.platform_label || prof.platform_id,
            prof.display_name || cleanVal,
            prof.url,
            badgeText
          );
        } else if (data.type === "complete") {
          if (tabStatus) {
            tabStatus.textContent = `[OK] ${targetHits} HITS`;
            tabStatus.style.color = "var(--emerald)";
          }
          if (currentSource) {
            currentSource.close();
            currentSource = null;
          }
          // Move automatically to next target vector without user click!
          setTimeout(() => {
            runStreamForTarget(idx + 1);
          }, 300);
        }
      } catch (err) {
        console.warn("SSE parse error", err);
      }
    };

    currentSource.onerror = () => {
      if (tabStatus) {
        tabStatus.textContent = `[OK] ${targetHits} HITS`;
        tabStatus.style.color = "var(--emerald)";
      }
      if (currentSource) {
        currentSource.close();
        currentSource = null;
      }
      // On error, also automatically advance to next target
      setTimeout(() => {
        runStreamForTarget(idx + 1);
      }, 300);
    };
  }

  // Wire manual tab clicks to allow user to jump or re-run a specific target
  if (targets.length > 1) {
    targets.forEach((_, idx) => {
      const btn = document.getElementById(`${scannerId}-tab-${idx}`);
      if (btn) {
        btn.addEventListener("click", () => {
          runStreamForTarget(idx);
        });
      }
    });
  }

  // Kick off automatic sequential multi-vector scan starting from target 0
  runStreamForTarget(0);
}

function appendOsintgramHubCard(hubData) {
  if (!hubData || !hubData.options || hubData.options.length === 0) return;
  const row = document.createElement("div");
  row.className = "message-row ai";

  const avatar = document.createElement("div");
  avatar.className = "message-avatar ai-avatar";
  avatar.textContent = "AR";

  const card = document.createElement("div");
  card.className = "osintgram-hub-card";

  const username = hubData.username || "target";
  const options = hubData.options || [];

  let optionsHtml = "";
  options.forEach((opt) => {
    optionsHtml += `
      <button class="osintgram-cmd-btn" onclick="executeOsintgramCmd('${escapeHtml(username)}', '${escapeHtml(opt.cmd)}')">
        <span class="cmd-label">${escapeHtml(opt.label)}</span>
        <span class="cmd-desc">${escapeHtml(opt.desc)}</span>
      </button>`;
  });

  card.innerHTML = `
    <div class="osintgram-hub-header">
      <div class="osintgram-hub-title">[ARGUS RECON HUB: @${escapeHtml(username)}]</div>
      <div class="osintgram-hub-badge">Interactive Recon</div>
    </div>
    <p class="osintgram-hub-subtitle">Detected target username. Click an option below or type the command in chat:</p>
    <div class="osintgram-hub-grid">
      ${optionsHtml}
    </div>
  `;

  row.appendChild(avatar);
  row.appendChild(card);
  Dom.stream.appendChild(row);
  scrollBottom();
}

async function executeOsintgramCmd(username, command) {
  if (!State.conversationId) return;

  // Render user command in chat
  appendMessage("user", `${command}`);
  const signal = beginRequestAbort();
  lockInput(`Running Osintgram ${command}…`);
  const typingId = appendTyping();

  try {
    const res = await postJson(`/api/chat/conversations/${State.conversationId}/osintgram`, {
      command: command,
      username: username
    }, { signal });
    removeElement(typingId);
    if (State.userStopped) return;
    unlockInput();
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    if (State.userStopped) return;
    await handleServerResponse(data);
  } catch (err) {
    removeElement(typingId);
    if (err.name === "AbortError" || State.userStopped) return;
    unlockInput();
    appendErrorMessage("Osintgram execution error: " + err.message);
  }
}

let activityCardId = null;

function upsertActivityCard(activities) {
  let card;
  if (activityCardId) {
    card = document.getElementById(activityCardId);
  }

  if (!card) {
    const row = document.createElement("div");
    row.className = "message-row ai";
    activityCardId = "activity-" + Date.now();
    row.id = activityCardId + "-row";

    const avatar = document.createElement("div");
    avatar.className = "message-avatar ai-avatar";
    avatar.textContent = "AR";

    card = document.createElement("div");
    card.className = "activity-card";
    card.id = activityCardId;

    row.appendChild(avatar);
    row.appendChild(card);
    Dom.stream.appendChild(row);
  }

  // Re-render activities
  card.innerHTML = "";
  for (const a of activities) {
    let status = a.status || "idle";
    if (status === "done" || status === "success") status = "complete";
    const icon   = statusIcon(status);
    const badgeColor = badgeStyle(status);
    const labelText = a.label || a.message || a.step || a.name || a.title || "Executing investigative task...";

    const arow = document.createElement("div");
    arow.className = "activity-row";
    arow.innerHTML = `
      <div class="activity-icon ${status}">${icon}</div>
      <div class="activity-label">${escapeHtml(labelText)}</div>
      ${a.badge ? `<span class="activity-badge" style="${badgeColor}">${escapeHtml(a.badge)}</span>` : ""}
    `;

    if (a.detail) {
      arow.style.cursor = "pointer";
      const detail = document.createElement("div");
      detail.className = "activity-detail";
      detail.innerHTML = renderMarkdown(a.detail);

      arow.addEventListener("click", () => {
        detail.classList.toggle("open");
      });

      card.appendChild(arow);
      card.appendChild(detail);
    } else {
      card.appendChild(arow);
    }
  }

  scrollBottom();
}

function appendReportCard(report) {
  const row = document.createElement("div");
  row.className = "message-row ai";

  const avatar = document.createElement("div");
  avatar.className = "message-avatar ai-avatar";
  avatar.textContent = "AR";

  const card = document.createElement("div");
  card.className = "report-card";

  const confLevel = (report.confidence_level || "medium").toLowerCase();
  const fullMarkdown = report.markdown || report.summary || "No findings recorded.";
  const rawJsonFormatted = "```json\n" + JSON.stringify(report, null, 2) + "\n```";
  const tabs = ["Intelligence Dossier", "Signals & Tool Telemetry", "Raw Evidence JSON"];
  const tabContents = [
    fullMarkdown,
    report.evidence_summary || "No tool signals recorded.",
    rawJsonFormatted,
  ];

  let tabsHtml = "";
  tabs.forEach((t, i) => {
    tabsHtml += `<button class="report-tab${i === 0 ? " active" : ""}" data-idx="${i}">[ ${t.toUpperCase()} ]</button>`;
  });

  let contentPanels = "";
  const tabId = "rpanel-" + Date.now();
  tabContents.forEach((c, i) => {
    contentPanels += `<div id="${tabId}-${i}" class="report-body" style="${i !== 0 ? "display:none" : ""}">${renderMarkdown(c)}</div>`;
  });

  card.innerHTML = `
    <div class="report-header">
      <div class="report-title">
        <span class="report-pulse-dot">●</span> OSINT Executive Intelligence Dossier
        <span class="confidence-chip ${confLevel}" style="margin-left:0.75rem">${confLevel.toUpperCase()} CONFIDENCE</span>
      </div>
    </div>
    <div class="report-tabs" id="${tabId}-tabs">${tabsHtml}</div>
    ${contentPanels}
    <div class="report-footer">
      <button class="btn btn-outline btn-sm" onclick="exportReport('markdown')">[ [EXPORT] EXPORT MARKDOWN ]</button>
      <button class="btn btn-outline btn-sm" onclick="exportReport('json')">[ [DOC] EXPORT RAW JSON ]</button>
      <button class="btn btn-ghost btn-sm" onclick="exportReport('copy')">[ [CLIP] COPY BRIEFING ]</button>
    </div>`;

  // Wire tabs
  const tabBtns = card.querySelectorAll(".report-tab");
  tabBtns.forEach((btn, i) => {
    btn.addEventListener("click", () => {
      tabBtns.forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      tabContents.forEach((_, j) => {
        const panel = card.querySelector(`#${tabId}-${j}`);
        if (panel) panel.style.display = j === i ? "" : "none";
      });
    });
  });

  row.appendChild(avatar);
  row.appendChild(card);
  Dom.stream.appendChild(row);
  scrollBottom();
}

// ────────────────────────────────────────────────────────────────
// Status + lock helpers
// ────────────────────────────────────────────────────────────────
const OG_SEND_BTN_HTML = '<span>Send</span><svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/></svg>';
const OG_STOP_BTN_HTML = '<svg viewBox="0 0 24 24" width="12" height="12" fill="currentColor" aria-hidden="true"><rect x="6" y="6" width="12" height="12" rx="2"/></svg><span>Stop</span>';

function lockInput(label = "Working…") {
  State.inputLocked = true;
  if (Dom.sendBtn) {
    Dom.sendBtn.disabled = false;
    Dom.sendBtn.classList.add("is-stopping");
    Dom.sendBtn.setAttribute("aria-label", "Stop active prompt");
    Dom.sendBtn.innerHTML = OG_STOP_BTN_HTML;
  }
  if (Dom.stopBtn) Dom.stopBtn.style.display = "inline-flex";
  Dom.textarea.disabled = true;
  if (Dom.headerStatus) Dom.headerStatus.textContent = label;
  if (Dom.statusDot) {
    Dom.statusDot.classList.remove("offline", "warning");
  }
}

function unlockInput() {
  State.inputLocked = false;
  Dom.textarea.disabled = false;
  Dom.textarea.focus();
  if (Dom.sendBtn) {
    Dom.sendBtn.classList.remove("is-stopping");
    Dom.sendBtn.setAttribute("aria-label", "Send");
    Dom.sendBtn.innerHTML = OG_SEND_BTN_HTML;
    Dom.sendBtn.disabled = Dom.textarea.value.trim() === "";
  }
  if (Dom.stopBtn) Dom.stopBtn.style.display = "none";
}

function setStatus(type, label) {
  if (Dom.headerStatus) Dom.headerStatus.textContent = label;
  if (Dom.statusDot) {
    Dom.statusDot.classList.remove("offline", "warning");
    if (type === "warning") Dom.statusDot.classList.add("warning");
    else if (type === "offline") Dom.statusDot.classList.add("offline");
  }
}

function hideWelcome() {
  if (Dom.welcomeState) {
    Dom.welcomeState.style.transition = "opacity 0.2s";
    Dom.welcomeState.style.opacity = "0";
    setTimeout(() => { if (Dom.welcomeState) Dom.welcomeState.remove(); }, 220);
    Dom.welcomeState = null;
  }
}

// ────────────────────────────────────────────────────────────────
// Toast
// ────────────────────────────────────────────────────────────────
function toast(msg, type = "info") {
  if (!Dom.toasts) return;
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.setAttribute("data-state", "entering");
  el.textContent = msg;
  Dom.toasts.appendChild(el);

  requestAnimationFrame(() => {
    requestAnimationFrame(() => {
      el.setAttribute("data-state", "open");
    });
  });

  setTimeout(() => {
    if (!el.parentNode) return;
    el.setAttribute("data-state", "closing");
    setTimeout(() => {
      if (el.parentNode) el.remove();
    }, 240);
  }, 3800);
}

function appendFollowupChips(followups) {
  if (!followups || !Array.isArray(followups) || followups.length === 0) return;
  const container = document.createElement("div");
  container.className = "followup-chips-container";

  const title = document.createElement("div");
  title.className = "followup-title";
  title.innerHTML = "[ACTIONABLE PIVOTS & RECOMMENDED LEADS]";
  container.appendChild(title);

  const row = document.createElement("div");
  row.className = "followup-chips-row";

  followups.forEach(item => {
    const text = typeof item === "string" ? item : (item.label || item.text || item.title || "");
    if (!text) return;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "followup-chip-btn";
    btn.innerHTML = `<span>[⌖]</span> ${escapeHtml(text)}`;
    btn.onclick = () => {
      const q = typeof item === "string" ? item : (item.target ? `Investigate @${item.target}` : text);
      const targetInput = Dom.textarea || document.getElementById("composer-textarea");
      if (targetInput) {
        targetInput.value = q;
        targetInput.focus();
        handleSend();
      }
    };
    row.appendChild(btn);
  });

  container.appendChild(row);
  Dom.stream.appendChild(container);
  scrollBottom();
}

function appendMediaForensicsCard(data) {
  if (!data) return;
  const row = document.createElement("div");
  row.className = "message-row ai";

  const avatar = document.createElement("div");
  avatar.className = "message-avatar ai-avatar";
  avatar.textContent = "AR";

  const card = document.createElement("div");
  card.className = "media-forensics-card";

  const exif = data.exif || {};
  const vision = data.vision || {};
  const rev = data.reverse_search || {};

  let gpsHtml = "";
  if (exif.gps && exif.gps.latitude && exif.gps.longitude) {
    gpsHtml = `
      <div class="exif-gps-row" style="margin-top:0.4rem;padding:0.4rem;background:rgba(0,255,102,0.06);border:1px solid rgba(0,255,102,0.25);border-radius:4px">
        <span><b>[GPS COORDS]:</b> ${escapeHtml(String(exif.gps.latitude))}, ${escapeHtml(String(exif.gps.longitude))}</span>
        <a href="${escapeHtml(exif.gps.maps_url)}" target="_blank" rel="noopener noreferrer" class="btn-gps-map" style="margin-left:0.5rem;color:var(--cyan);font-weight:700">[ [MAP] Open in Google Maps ]</a>
      </div>
    `;
  }

  let exifDetailsHtml = "";
  if (exif.has_exif) {
    exifDetailsHtml = `
      <div class="forensics-detail-item"><b>Camera:</b> ${escapeHtml(exif.camera_make || '')} ${escapeHtml(exif.camera_model || 'N/A')}</div>
      <div class="forensics-detail-item"><b>Capture Date:</b> ${escapeHtml(exif.datetime_original || 'N/A')}</div>
      <div class="forensics-detail-item"><b>Software:</b> ${escapeHtml(exif.software || 'N/A')}</div>
      <div class="forensics-detail-item"><b>Dimensions:</b> ${escapeHtml(exif.dimensions || 'N/A')} (${escapeHtml(exif.format || '')})</div>
      ${gpsHtml}
    `;
  } else {
    exifDetailsHtml = `
      <div class="forensics-note-tag" style="color:var(--text-muted);font-size:0.75rem;margin-bottom:0.3rem">// ${escapeHtml(exif.note || "EXIF stripped by platform CDN for privacy")}</div>
      <div class="forensics-detail-item" style="font-size:0.75rem"><b>Dimensions:</b> ${escapeHtml(exif.dimensions || 'N/A')} (${escapeHtml(exif.format || '')})</div>
    `;
  }

  let ocrHtml = "";
  if (vision.ocr_text && vision.ocr_text.length > 0) {
    const ocrChips = vision.ocr_text.map(t => {
      return `<button type="button" class="ocr-word-chip" onclick="if(Dom.input){Dom.input.value='Investigate keyword ${escapeHtml(t)}';sendMessage();}">${escapeHtml(t)}</button>`;
    }).join(" ");
    ocrHtml = `
      <div class="forensics-sub-block" style="margin-top:0.6rem">
        <div class="forensics-sub-label" style="font-size:0.72rem;color:var(--cyan);font-weight:700">[OCR] TRANSCRIBED VISIBLE TEXT:</div>
        <div class="ocr-chips-row" style="display:flex;flex-wrap:wrap;gap:0.4rem;margin-top:0.3rem">${ocrChips}</div>
      </div>
    `;
  }

  let landmarksHtml = "";
  if (vision.landmarks && vision.landmarks.length > 0) {
    landmarksHtml = `
      <div class="forensics-sub-block" style="margin-top:0.6rem">
        <div class="forensics-sub-label" style="font-size:0.72rem;color:var(--emerald);font-weight:700">[LANDMARK] RECOGNIZED SITES / GEOGRAPHY:</div>
        <div class="landmarks-list" style="font-size:0.8rem;color:#f0fdf4;margin-top:0.2rem">${escapeHtml(vision.landmarks.join(" • "))}</div>
      </div>
    `;
  }

  const matchedProfiles = data.matched_profiles || [];
  let profilesHtml = "";
  if (matchedProfiles.length > 0) {
    const pBadges = matchedProfiles.map(p => {
      let icon = "[WEB]";
      const pLow = (p.platform || "").toLowerCase();
      if (pLow.includes("pinterest")) icon = "[PIN]";
      else if (pLow.includes("threads")) icon = "[THR]";
      else if (pLow.includes("telegram")) icon = "[TG]";
      else if (pLow.includes("github")) icon = "[GH]";
      else if (pLow.includes("reddit")) icon = "[RD]";
      else if (pLow.includes("youtube")) icon = "▶️";
      else if (pLow.includes("linktree")) icon = "[LT]";
      else if (pLow.includes("linkedin")) icon = "[IN]";
      else if (pLow.includes("twitter")) icon = "[X]";
      else if (pLow.includes("facebook")) icon = "[FB]";

      return `
        <a href="${escapeHtml(p.url)}" target="_blank" rel="noopener noreferrer" class="matched-profile-badge" title="Open verified ${escapeHtml(p.platform)} profile">
          <span>${icon}</span>
          <span style="font-weight:700">${escapeHtml(p.platform)}</span>: @${escapeHtml(p.username)}
          <span style="opacity:0.7">↗</span>
        </a>
      `;
    }).join(" ");

    profilesHtml = `
      <div class="forensics-sub-block" style="margin-top:0.7rem;padding:0.6rem;background:rgba(56,189,248,0.06);border:1px solid rgba(56,189,248,0.25);border-radius:4px">
        <div style="font-size:0.72rem;color:var(--cyan);font-weight:800;display:flex;align-items:center;justify-content:space-between;margin-bottom:0.4rem">
          <span>[DISCOVERED ACTIVE PROFILES // CROSS-PLATFORM]:</span>
          <span class="hud-badge" style="background:rgba(56,189,248,0.15);color:#38bdf8;padding:1px 5px;font-size:0.62rem">${matchedProfiles.length} verified</span>
        </div>
        <div style="display:flex;flex-wrap:wrap;gap:0.4rem">${pBadges}</div>
      </div>
    `;
  }

  const reverseMatches = data.reverse_matches || [];
  let matchesHtml = "";
  if (reverseMatches.length > 0) {
    const topMatches = reverseMatches.slice(0, 6);
    const mRows = topMatches.map(m => {
      return `
        <div class="reverse-match-row">
          <span class="rev-match-platform">${escapeHtml(m.platform || 'Web')}</span>
          <span class="rev-match-domain">${escapeHtml(m.domain || '')}</span>
          <span style="color:var(--text-muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:240px">${escapeHtml(m.title || '')}</span>
          <a href="${escapeHtml(m.url)}" target="_blank" rel="noopener noreferrer" class="rev-match-link">[ View Source ↗ ]</a>
        </div>
      `;
    }).join("");

    matchesHtml = `
      <div class="forensics-sub-block" style="margin-top:0.7rem;padding:0.6rem;background:rgba(16,185,129,0.05);border:1px solid rgba(16,185,129,0.25);border-radius:4px">
        <div style="font-size:0.72rem;color:#10b981;font-weight:800;display:flex;align-items:center;justify-content:space-between;margin-bottom:0.4rem">
          <span>[BING VISUAL SEARCH — WEB COPIES & SITES]:</span>
          <span class="hud-badge" style="background:rgba(16,185,129,0.15);color:#10b981;padding:1px 5px;font-size:0.62rem">${reverseMatches.length} web matches</span>
        </div>
        <div style="display:flex;flex-direction:column;gap:0.25rem">${mRows}</div>
      </div>
    `;
  }

  const summaryText = data.autonomous_summary || vision.visual_summary || "Multi-engine reverse image search completed.";

  card.innerHTML = `
    <div class="media-forensics-header" style="display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid rgba(0,255,102,0.2);padding-bottom:0.5rem;margin-bottom:0.75rem">
      <div style="display:flex;align-items:center;gap:0.5rem">
        <span class="tactical-tag">[MEDIA]</span>
        <span style="color:#00ff66;font-weight:800;font-size:0.88rem;letter-spacing:0.04em">VISUAL FORENSICS & REVERSE SEARCH</span>
      </div>
      <span class="hud-badge" style="font-size:0.68rem;padding:2px 7px;background:rgba(0,255,102,0.12);border:1px solid rgba(0,255,102,0.3);color:#00ff66;border-radius:3px">VERIFIED ASSET</span>
    </div>

    <div style="display:grid;grid-template-columns:1fr 1fr;gap:0.75rem;margin-bottom:0.5rem">
      <div class="forensics-box">
        <div class="forensics-box-title" style="color:var(--emerald)">EXIF METADATA</div>
        ${exifDetailsHtml}
      </div>
      <div class="forensics-box">
        <div class="forensics-box-title" style="color:var(--cyan)">1-CLICK REVERSE SEARCH</div>
        <div class="reverse-search-btn-group" style="display:flex;flex-direction:column;gap:0.35rem;margin-top:0.4rem">
          <a href="${escapeHtml(rev.google_lens || '#')}" target="_blank" rel="noopener noreferrer" class="rev-btn google" style="font-size:0.72rem;padding:3px 8px;border-radius:3px;background:rgba(66,133,244,0.12);color:#60a5fa;border:1px solid rgba(66,133,244,0.4);text-decoration:none;font-weight:600">
            [LENS] Google Lens
          </a>
          <a href="${escapeHtml(rev.yandex_images || '#')}" target="_blank" rel="noopener noreferrer" class="rev-btn yandex" style="font-size:0.72rem;padding:3px 8px;border-radius:3px;background:rgba(255,0,0,0.12);color:#f87171;border:1px solid rgba(255,0,0,0.4);text-decoration:none;font-weight:600">
            [YANDEX] Yandex Visual
          </a>
          <a href="${escapeHtml(rev.bing_visual || '#')}" target="_blank" rel="noopener noreferrer" class="rev-btn bing" style="font-size:0.72rem;padding:3px 8px;border-radius:3px;background:rgba(0,164,239,0.12);color:#38bdf8;border:1px solid rgba(0,164,239,0.4);text-decoration:none;font-weight:600">
            [BING] Bing Visual
          </a>
          <a href="${escapeHtml(rev.tineye || '#')}" target="_blank" rel="noopener noreferrer" class="rev-btn tineye" style="font-size:0.72rem;padding:3px 8px;border-radius:3px;background:rgba(168,85,247,0.12);color:#c084fc;border:1px solid rgba(168,85,247,0.4);text-decoration:none;font-weight:600">
            [TINEYE] TinEye
          </a>
        </div>
      </div>
    </div>

    ${profilesHtml}
    ${matchesHtml}
    ${ocrHtml}
    ${landmarksHtml}

    <div class="forensics-summary-bar">
      <div class="forensics-summary-title">[MULTI-ENGINE REVERSE SEARCH DOSSIER]:</div>
      <span class="forensics-summary-text">${escapeHtml(summaryText)}</span>
    </div>
  `;

  row.appendChild(avatar);
  row.appendChild(card);
  Dom.stream.appendChild(row);
  scrollBottom();
}

function appendSocialGraphCard(data) {
  if (!data) return;
  const accounts = data.accounts || [];
  const celebs = (data.celebrity_classification && data.celebrity_classification.celebrities) || [];
  const brands = (data.celebrity_classification && data.celebrity_classification.brands) || [];
  const count = data.count || accounts.length;
  const action = data.action || "followings";
  const totalCount = data.total_count || (action === "followings" ? data.total_following : data.total_followers);

  const isEmpty = (accounts.length === 0 && celebs.length === 0 && brands.length === 0);
  if (isEmpty && !count && !totalCount) return;

  const row = document.createElement("div");
  row.className = "message-row ai";

  const avatar = document.createElement("div");
  avatar.className = "message-avatar ai-avatar";
  avatar.textContent = "AR";

  const card = document.createElement("div");
  card.className = "social-graph-card";

  const uname = data.username || "target";
  const label = action === "followings" ? "Following Network" : "Followers Network";
  const countLabel = (totalCount && totalCount > count)
    ? `${Number(count).toLocaleString()} mapped of ${Number(totalCount).toLocaleString()}`
    : `${Number(count).toLocaleString()} accounts`;

  // Meta Boundary Alert when accounts list couldn't be paginated anonymously
  let boundaryHtml = "";
  if (isEmpty) {
    boundaryHtml = `
      <div class="social-boundary-card">
        <div class="social-boundary-header">
          <span class="social-boundary-icon">[LOCKED]</span>
          <div>
            <div class="social-boundary-title">Instagram Session Authentication Required</div>
            <div class="social-boundary-subtitle">Target <b>@${escapeHtml(uname)}</b> has <b>${countLabel}</b>. Meta restricts anonymous following pagination.</div>
          </div>
        </div>
        <div class="social-boundary-actions">
          <button type="button" class="btn-boundary-action primary" onclick="openInstagramSessionModal()">
            [AUTH] Connect Instagram Session (Reveal All)
          </button>
          <button type="button" class="btn-boundary-action secondary" onclick="if(Dom.input){Dom.input.value='following: @${escapeHtml(uname)} ';Dom.input.focus();}">
            [IMPORT] Paste Known Handles
          </button>
        </div>
      </div>
    `;
  }

  let celebsHtml = "";
  if (celebs.length > 0) {
    const celebPills = celebs.map(c => {
      const fc = c.follower_count ? ` <span class="celeb-pill-followers">(${Number(c.follower_count).toLocaleString()} flw)</span>` : "";
      return `<button type="button" class="celebrity-pill" onclick="if(Dom.input){Dom.input.value='Deep scan celebrity @${escapeHtml(c.username)}';sendMessage();}">${escapeHtml(c.label || '[VIP]')} <b>@${escapeHtml(c.username)}</b>${fc}</button>`;
    }).join(" ");
    celebsHtml = `
      <div class="social-sub-block" style="margin-top:0.75rem">
        <div class="social-sub-label">[VERIFIED & PROMINENT ACCOUNTS] (${celebs.length}):</div>
        <div class="celeb-pills-row" style="display:flex;flex-wrap:wrap;gap:0.4rem;margin-top:0.4rem">${celebPills}</div>
      </div>
    `;
  }

  let brandsHtml = "";
  if (brands.length > 0) {
    const brandPills = brands.map(b => {
      return `<button type="button" class="brand-pill" onclick="if(Dom.input){Dom.input.value='Inspect brand @${escapeHtml(b.username)}';sendMessage();}">[ENTITY] @${escapeHtml(b.username)}</button>`;
    }).join(" ");
    brandsHtml = `
      <div class="social-sub-block" style="margin-top:0.6rem">
        <div class="social-sub-label brand">[AFFILIATED BRANDS & ORGANISATIONS]:</div>
        <div class="brand-pills-row" style="display:flex;flex-wrap:wrap;gap:0.4rem;margin-top:0.3rem">${brandPills}</div>
      </div>
    `;
  }

  // Render authentic accounts list
  let accountsListHtml = "";
  if (accounts.length > 0) {
    const chips = accounts.map((a, idx) => {
      const u = a.username || a.handle || "";
      const fn = a.full_name ? `<span class="chip-fullname">${escapeHtml(a.full_name)}</span>` : "";
      const vBadge = a.is_verified ? `<span class="chip-badge verified" title="Verified">[OK]</span>` : "";
      const pBadge = a.is_private ? `<span class="chip-badge private" title="Private">[LOCKED]</span>` : "";
      const hideClass = idx >= 36 ? " ig-chip-overflow" : "";
      return `<div class="ig-social-chip${hideClass}" data-uname="${escapeHtml(u.toLowerCase())}" data-name="${escapeHtml((a.full_name || '').toLowerCase())}" onclick="if(Dom.input){Dom.input.value='Deep scan Instagram account @${escapeHtml(u)}';sendMessage();}" title="Click to investigate @${escapeHtml(u)}"><span class="chip-handle">@${escapeHtml(u)}</span>${fn}${vBadge}${pBadge}</div>`;
    }).join("");

    const overflowBtn = accounts.length > 36
      ? `<button type="button" class="btn-toggle-chips" onclick="toggleSocialChipsOverflow(this)">Show all ${accounts.length} accounts (${accounts.length - 36} more)</button>`
      : "";

    accountsListHtml = `
      <div class="social-accounts-section" style="margin-top:0.85rem">
        <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:0.45rem">
          <div class="social-section-title">AUTHENTIC ACCOUNTS MATRIX (${accounts.length}):</div>
          <input type="text" class="social-filter-input" placeholder="Filter handles or names…" oninput="filterSocialGraphChips(this)" autocomplete="off">
        </div>
        <div class="social-chips-grid">
          ${chips}
        </div>
        ${overflowBtn}
      </div>
    `;
  }

  // Render authentic followers if present
  let followersListHtml = "";
  const followers = data.followers || [];
  if (followers.length > 0) {
    const fChips = followers.map(f => {
      const u = f.username || f.handle || "";
      const fn = f.full_name ? `<span class="chip-fullname">${escapeHtml(f.full_name)}</span>` : "";
      const vBadge = f.is_verified ? `<span class="chip-badge verified" title="Verified">[OK]</span>` : "";
      return `<div class="ig-social-chip" onclick="if(Dom.input){Dom.input.value='Deep scan Instagram account @${escapeHtml(u)}';sendMessage();}" title="Follower @${escapeHtml(u)}"><span class="chip-handle">@${escapeHtml(u)}</span>${fn}${vBadge}</div>`;
    }).join("");
    followersListHtml = `
      <div class="social-followers-section" style="margin-top:0.75rem">
        <div class="social-section-title" style="margin-bottom:0.4rem">IDENTIFIED FOLLOWERS (${followers.length}):</div>
        <div class="social-chips-grid">${fChips}</div>
      </div>
    `;
  }

  const hintHtml = isEmpty ? "" : `
    <div class="social-pivot-hint">
      <b>[PIVOT]</b> Click any account handle to launch an immediate deep cross-correlation probe.
    </div>
  `;

  card.innerHTML = `
    <div class="social-graph-header">
      <div style="display:flex;align-items:center;gap:0.5rem">
        <span class="tactical-tag">[NETWORK]</span>
        <span class="social-graph-heading">INSTAGRAM SOCIAL GRAPH</span>
        <span class="social-hud-badge">${escapeHtml(label.toUpperCase())}</span>
      </div>
      <span class="social-target-meta">Target: <b class="social-target-handle">@${escapeHtml(uname)}</b> | <span class="social-target-count">${countLabel}</span></span>
    </div>
    ${boundaryHtml}
    ${celebsHtml}
    ${brandsHtml}
    ${accountsListHtml}
    ${followersListHtml}
    ${hintHtml}
  `;

  row.appendChild(avatar);
  row.appendChild(card);
  Dom.stream.appendChild(row);

  // GSAP 3 staggered animation
  if (window.gsap) {
    gsap.from(card, { y: 14, autoAlpha: 0, duration: 0.24, ease: "power2.out" });
    const chipsList = card.querySelectorAll(".ig-social-chip:not(.ig-chip-overflow)");
    if (chipsList.length > 0) {
      gsap.from(chipsList, { scale: 0.94, autoAlpha: 0, stagger: 0.015, duration: 0.2, ease: "power2.out" });
    }
  }

  scrollBottom();
}

function toggleSocialChipsOverflow(btn) {
  const parent = btn.closest(".social-accounts-section");
  if (!parent) return;
  const isExpanded = parent.classList.toggle("is-expanded");
  btn.textContent = isExpanded ? "Show fewer accounts" : `Show all (${parent.querySelectorAll('.ig-social-chip').length} accounts)`;
}

function filterSocialGraphChips(input) {
  const q = (input.value || "").trim().toLowerCase();
  const parent = input.closest(".social-accounts-section");
  if (!parent) return;
  const chips = parent.querySelectorAll(".ig-social-chip");
  chips.forEach(c => {
    const u = c.getAttribute("data-uname") || "";
    const n = c.getAttribute("data-name") || "";
    if (!q || u.includes(q) || n.includes(q)) {
      c.style.display = "";
    } else {
      c.style.display = "none";
    }
  });
}

function appendClosestFriendsCard(friends) {
  if (!Array.isArray(friends) || friends.length === 0) return;
  const row = document.createElement("div");
  row.className = "message-row ai";

  const avatar = document.createElement("div");
  avatar.className = "message-avatar ai-avatar";
  avatar.textContent = "AR";

  const card = document.createElement("div");
  card.className = "closest-friends-card";

  const cardsHtml = friends.map((f, idx) => {
    const u = f.username || "";
    const score = f.affinity_score || 0;
    const reasons = (f.reasons || []).map(r => `<span class="friend-reason-tag">${escapeHtml(r)}</span>`).join(" ");
    const medal = idx === 0 ? "[RANK 1]" : idx === 1 ? "[RANK 2]" : idx === 2 ? "[RANK 3]" : `#${idx + 1}`;
    return `
      <div class="closest-friend-item" onclick="if(Dom.input){Dom.input.value='Deep scan Instagram account @${escapeHtml(u)}';sendMessage();}" title="Click to investigate companion @${escapeHtml(u)}">
        <div class="friend-rank-badge">${medal}</div>
        <div class="friend-info">
          <div class="friend-handle">@${escapeHtml(u)} <span class="friend-score">Score: ${score}</span></div>
          <div class="friend-reasons">${reasons}</div>
        </div>
      </div>
    `;
  }).join("");

  card.innerHTML = `
    <div style="display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid var(--border);padding-bottom:0.5rem;margin-bottom:0.65rem">
      <div style="display:flex;align-items:center;gap:0.5rem">
        <span class="tactical-tag">[GRAPH]</span>
        <span style="color:var(--text-primary);font-weight:700;font-size:0.84rem;letter-spacing:0.06em;font-family:var(--font-mono)">CLOSEST FRIENDS & INNER CIRCLE</span>
      </div>
      <span class="hud-badge" style="font-size:0.68rem;padding:2px 7px;background:var(--bg-elevated);border:1px solid var(--border);color:var(--text-secondary);border-radius:3px">${friends.length} COMPANIONS IDENTIFIED</span>
    </div>
    <div class="closest-friends-grid">
      ${cardsHtml}
    </div>
    <div style="margin-top:0.5rem;font-size:0.72rem;color:var(--text-muted)">
      [METRIC] Multi-signal affinity scoring across mutual follows, candid tagged photos, and outbound comments.
    </div>
  `;

  row.appendChild(avatar);
  row.appendChild(card);
  Dom.stream.appendChild(row);

  if (window.gsap) {
    gsap.from(card, { y: 14, autoAlpha: 0, duration: 0.24, ease: "power2.out" });
  }
  scrollBottom();
}

function appendChronoRhythmCard(rhythm) {
  if (!rhythm || !rhythm.total_posts_analyzed) return;
  const row = document.createElement("div");
  row.className = "message-row ai";

  const avatar = document.createElement("div");
  avatar.className = "message-avatar ai-avatar";
  avatar.textContent = "AR";

  const card = document.createElement("div");
  card.className = "chrono-rhythm-card";

  const buckets = rhythm.buckets || {};
  const peak = rhythm.peak_active_window || "Unknown";
  const total = rhythm.total_posts_analyzed || 0;

  function renderBar(label, count, pct) {
    return `
      <div class="rhythm-bar-row">
        <div class="rhythm-bar-label">${label}</div>
        <div class="rhythm-bar-track">
          <div class="rhythm-bar-fill" style="width:${pct}%"></div>
        </div>
        <div class="rhythm-bar-val">${count} (${pct}%)</div>
      </div>
    `;
  }

  const bHtml = [
    renderBar("[06:00-12:00] Morning (06:00 - 12:00 IST)", buckets.morning?.count || 0, buckets.morning?.percentage || 0),
    renderBar("[12:00-17:00] Afternoon (12:00 - 17:00 IST)", buckets.afternoon?.count || 0, buckets.afternoon?.percentage || 0),
    renderBar("[17:00-22:00] Evening (17:00 - 22:00 IST)", buckets.evening?.count || 0, buckets.evening?.percentage || 0),
    renderBar("[22:00-06:00] Night (22:00 - 06:00 IST)", buckets.late_night?.count || 0, buckets.late_night?.percentage || 0),
  ].join("");

  card.innerHTML = `
    <div style="display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid var(--border);padding-bottom:0.5rem;margin-bottom:0.65rem">
      <div style="display:flex;align-items:center;gap:0.5rem">
        <span style="font-size:1.1rem">⏳</span>
        <span style="color:var(--text-primary);font-weight:700;font-size:0.84rem;letter-spacing:0.06em;font-family:var(--font-mono)">CHRONO-RHYTHM ACTIVITY RADAR</span>
      </div>
      <span class="hud-badge" style="font-size:0.68rem;padding:2px 7px;background:var(--bg-elevated);border:1px solid var(--border);color:var(--text-secondary);border-radius:3px">PEAK: ${escapeHtml(peak.toUpperCase())}</span>
    </div>
    <div class="rhythm-bars-container">
      ${bHtml}
    </div>
    <div style="margin-top:0.5rem;font-size:0.72rem;color:var(--text-muted)">
      [TIME] Analyzed from ${total} timestamped posts & stories normalized to Indian Standard Time (IST).
    </div>
  `;

  row.appendChild(avatar);
  row.appendChild(card);
  Dom.stream.appendChild(row);

  if (window.gsap) {
    gsap.from(card, { y: 14, autoAlpha: 0, duration: 0.24, ease: "power2.out" });
  }
  scrollBottom();
}

function appendInterestCard(data) {
  if (!data) return;
  const row = document.createElement("div");
  row.className = "message-row ai";

  const avatar = document.createElement("div");
  avatar.className = "message-avatar ai-avatar";
  avatar.textContent = "AR";

  const card = document.createElement("div");
  card.className = "interest-profile-card";

  const interests = data.interests || data.top_interests || (data.profile && (data.profile.interests || data.profile.top_interests)) || [];
  const aiSummary = data.ai_summary || (data.profile && data.profile.ai_summary) || "";
  const conf = (data.confidence || (data.profile && data.profile.confidence) || "MEDIUM").toUpperCase();

  if (interests.length === 0 && !aiSummary) return;

  let interestPillsHtml = "";
  if (interests.length > 0) {
    const pills = interests.map(i => {
      return `<span class="interest-cluster-pill">${escapeHtml(i)}</span>`;
    }).join(" ");
    interestPillsHtml = `
      <div style="margin-top:0.6rem">
        <div class="interest-section-title">[TARGET] DETECTED INTEREST CLUSTERS:</div>
        <div style="display:flex;flex-wrap:wrap;gap:0.4rem">${pills}</div>
      </div>
    `;
  }

  let summaryHtml = "";
  if (aiSummary) {
    summaryHtml = `
      <div class="interest-summary-box">
        <div class="interest-summary-title">[ARGUS PERSONA SYNTHESIS]:</div>
        <div class="interest-summary-text">${escapeHtml(aiSummary)}</div>
      </div>
    `;
  }

  card.innerHTML = `
    <div class="interest-header">
      <div style="display:flex;align-items:center;gap:0.5rem">
        <span class="tactical-tag">[ANALYTICS]</span>
        <span class="interest-heading">PERSONA & INTEREST INTELLIGENCE</span>
      </div>
      <span class="interest-confidence-badge">CONFIDENCE: ${escapeHtml(conf)}</span>
    </div>
    ${interestPillsHtml}
    ${summaryHtml}
  `;

  row.appendChild(avatar);
  row.appendChild(card);
  Dom.stream.appendChild(row);
  scrollBottom();
}

function appendEngagementCard(data) {
  if (!data) return;
  const row = document.createElement("div");
  row.className = "message-row ai";

  const avatar = document.createElement("div");
  avatar.className = "message-avatar ai-avatar";
  avatar.textContent = "AR";

  const card = document.createElement("div");
  card.className = "engagement-intelligence-card";

  const uname = data.username || "target";
  const tagged = data.tagged_analysis || {};
  const cmts = data.comments_analysis || {};
  const lk = data.likes_metrics || {};
  const events = (data.summary && data.summary.detected_events) || tagged.detected_events || [];
  const collabs = (data.summary && data.summary.top_collaborators) || [];
  const commenters = (data.summary && data.summary.top_commenters) || [];

  let eventsHtml = "";
  if (events.length > 0) {
    const pills = events.map(e => `<span class="tagged-event-pill">[TAGGED] ${escapeHtml(e)}</span>`).join(" ");
    eventsHtml = `
      <div style="margin-top:0.6rem">
        <div style="font-size:0.72rem;color:#c084fc;font-weight:700;margin-bottom:0.35rem">[TAGGED] TAGGED EVENTS & CONTEXT:</div>
        <div style="display:flex;flex-wrap:wrap;gap:0.4rem">${pills}</div>
      </div>
    `;
  }

  let collabsHtml = "";
  if (collabs.length > 0) {
    const pills = collabs.map(c => `<button type="button" class="collaborator-pill" onclick="if(Dom.input){Dom.input.value='Deep scan handle @${escapeHtml(c)}';sendMessage();}">[NETWORK] @${escapeHtml(c)}</button>`).join(" ");
    collabsHtml = `
      <div style="margin-top:0.6rem">
        <div style="font-size:0.72rem;color:#00d9ff;font-weight:700;margin-bottom:0.35rem">[COLLABORATORS] FREQUENT TAGGERS & NETWORK:</div>
        <div style="display:flex;flex-wrap:wrap;gap:0.4rem">${pills}</div>
      </div>
    `;
  }

  let commentersHtml = "";
  if (commenters.length > 0) {
    const pills = commenters.map(u => `<button type="button" class="commenter-bubble" onclick="if(Dom.input){Dom.input.value='Investigate commenter @${escapeHtml(u)}';sendMessage();}">@${escapeHtml(u)}</button>`).join(" ");
    commentersHtml = `
      <div style="margin-top:0.6rem">
        <div style="font-size:0.72rem;color:#10b981;font-weight:700;margin-bottom:0.35rem">[INNER CIRCLE] TOP COMMENTERS & ENGAGEMENT:</div>
        <div style="display:flex;flex-wrap:wrap;gap:0.4rem">${pills}</div>
      </div>
    `;
  }

  let statsHtml = "";
  const postsCount = lk.posts_audited || 0;
  if (postsCount > 0) {
    statsHtml = `
      <div class="engagement-stat-grid">
        <div class="engagement-stat-cell">
          <div class="engagement-stat-val">${Number(lk.total_likes || 0).toLocaleString()}</div>
          <div class="engagement-stat-lbl">Total Likes</div>
        </div>
        <div class="engagement-stat-cell">
          <div class="engagement-stat-val">${Number(lk.avg_likes || 0).toLocaleString()}</div>
          <div class="engagement-stat-lbl">Avg / Post</div>
        </div>
        <div class="engagement-stat-cell">
          <div class="engagement-stat-val">${Number(tagged.total_tagged_posts || (data.tagged_posts && data.tagged_posts.length) || 0).toLocaleString()}</div>
          <div class="engagement-stat-lbl">Tagged Posts</div>
        </div>
      </div>
    `;
  }

  // ── Authentic Tagged Candids & Photos Ledger ──────────────────────────────
  const taggedPosts = data.tagged_posts || (data.ledger && data.ledger.tagged_posts) || (data.summary && data.summary.tagged_posts) || [];
  let candidsHtml = "";
  if (taggedPosts.length > 0) {
    const cards = taggedPosts.slice(0, 12).map((tp, idx) => {
      const auth = (tp.author && tp.author.username) || tp.author || "user";
      const authUrl = `https://www.instagram.com/${escapeHtml(auth)}/`;
      const dateStr = tp.taken_at_utc || "Recent";
      const locName = (tp.location && tp.location.name) || tp.location || "";
      const mapsUrl = tp.location && tp.location.maps_url;
      const locTag = locName ? `<a href="${escapeHtml(mapsUrl || '#')}" target="_blank" rel="noopener noreferrer" class="tagged-candid-loc">[GEO] ${escapeHtml(locName)}</a>` : "";

      const capText = tp.caption ? `<div class="tagged-candid-caption">"${escapeHtml(tp.caption)}"</div>` : "";

      const coTags = (tp.co_tagged_users || []).filter(u => {
        const un = (u.username || u || '').toLowerCase();
        return un && un !== uname.toLowerCase();
      }).map(u => {
        const uName = u.username || u;
        return `<a href="https://www.instagram.com/${escapeHtml(uName)}/" target="_blank" rel="noopener noreferrer" class="tagged-candid-cotag-pill">[NETWORK] @${escapeHtml(uName)}</a>`;
      }).join(" ");
      const coTagsRow = coTags ? `<div class="tagged-candid-cotags"><span>Co-Tagged:</span> ${coTags}</div>` : "";

      const vis = tp.vision || {};
      let visionHtml = "";
      if (vis.scene_brief && vis.scene_brief !== "No direct media preview available.") {
        visionHtml += `<div class="tagged-candid-vision-brief">[SCENE] <em>${escapeHtml(vis.scene_brief)}</em></div>`;
      }
      if (vis.setting && vis.setting !== "Unknown" && vis.setting !== "Instagram Post / Story") {
        visionHtml += `<div class="tagged-candid-sub-meta" style="color:#38bdf8"><strong>[SETTING]:</strong> ${escapeHtml(vis.setting)}</div>`;
      }
      if (vis.ocr_text && vis.ocr_text.length > 0) {
        const ocrPills = vis.ocr_text.slice(0, 4).map(t => `<span class="tagged-ocr-pill">[OCR] ${escapeHtml(t)}</span>`).join(" ");
        visionHtml += `<div style="display:flex;flex-wrap:wrap;gap:4px;margin-top:4px">${ocrPills}</div>`;
      }
      if (vis.attire_and_style && vis.attire_and_style !== "Casual attire") {
        visionHtml += `<div class="tagged-candid-sub-meta" style="color:#f472b6"><strong>[ATTIRE]:</strong> ${escapeHtml(vis.attire_and_style)}</div>`;
      }

      const rev = tp.reverse_search || {};
      const imgUrl = tp.image_url || "";
      const postUrl = tp.post_url || "";
      const cardTitle = `Candid #${idx + 1} — @${auth}`;
      const cardSub = `${dateStr} ${locName ? '• ' + locName : ''}`;

      const imgTag = imgUrl
        ? `<div class="tagged-candid-thumb-wrap" onclick="openImageLightbox('${escapeHtml(imgUrl)}', '${escapeHtml(cardTitle)}', '${escapeHtml(cardSub)}', '${escapeHtml(postUrl)}', ${escapeHtml(JSON.stringify(rev))})" title="Click to view full photo">
             <img src="${escapeHtml(imgUrl)}" class="tagged-candid-thumb-img" alt="Candid photo" loading="lazy" referrerpolicy="no-referrer" onerror="this.parentElement.innerHTML='<span class=\\'tactical-tag\\'>[MEDIA]</span>'">
             <span class="tagged-candid-zoom-badge">[ZOOM]</span>
           </div>`
        : `<span class="tactical-tag">[MEDIA]</span>`;

      let revBar = `
        <div style="display:flex;flex-wrap:wrap;gap:4px;margin-top:0.4rem">
          ${postUrl ? `<a href="${escapeHtml(postUrl)}" target="_blank" rel="noopener noreferrer" class="hl-rev-btn lens" style="font-size:0.64rem;padding:3px 8px;background:rgba(255,255,255,0.08);color:#f8fafc">[VIEW POST]</a>` : ''}
          ${rev.google_lens && rev.google_lens !== '#' ? `<a href="${escapeHtml(rev.google_lens)}" target="_blank" rel="noopener noreferrer" class="hl-rev-btn lens" style="font-size:0.64rem;padding:3px 8px">[LENS] Google Lens</a>` : ''}
          ${rev.yandex_images && rev.yandex_images !== '#' ? `<a href="${escapeHtml(rev.yandex_images)}" target="_blank" rel="noopener noreferrer" class="hl-rev-btn yandex" style="font-size:0.64rem;padding:3px 8px">[YDX] Yandex</a>` : ''}
          ${rev.bing_visual && rev.bing_visual !== '#' ? `<a href="${escapeHtml(rev.bing_visual)}" target="_blank" rel="noopener noreferrer" class="hl-rev-btn bing" style="font-size:0.64rem;padding:3px 8px">[BING] Bing</a>` : ''}
        </div>
      `;

      return `
        <div class="tagged-candid-card">
          <div class="tagged-candid-thumb-box">${imgTag}</div>
          <div class="tagged-candid-content">
            <div class="tagged-candid-author-bar">
              <span style="font-size:0.75rem;font-weight:700">Uploaded by <a href="${authUrl}" target="_blank" rel="noopener noreferrer" class="tagged-candid-author">@${escapeHtml(auth)}</a></span>
              <span class="tagged-candid-date">[TIME] ${escapeHtml(dateStr)}</span>
            </div>
            ${locTag}
            ${capText}
            ${visionHtml}
            ${coTagsRow}
            ${revBar}
          </div>
        </div>
      `;
    }).join("");

    candidsHtml = `
      <div class="tagged-candids-section">
        <div style="font-size:0.75rem;color:#c084fc;font-weight:700;margin-bottom:0.4rem">[MEDIA] AUTHENTIC TAGGED CANDIDS & PHOTOS LEDGER (${taggedPosts.length} detected):</div>
        <div class="tagged-candids-grid">${cards}</div>
      </div>
    `;
  }

  // ── Outbound Comments & Conversations Feed ────────────────────────────────
  const minedComments = data.mined_comments || (data.ledger && data.ledger.mined_comments) || [];
  let commentsHtml = "";
  if (minedComments.length > 0) {
    const cBubbles = minedComments.slice(0, 15).map(c => {
      const isTarget = c.is_target;
      const bubbleClass = isTarget ? "target-authored" : "peer-mention";
      const icon = isTarget ? "[USER] Target Authored Comment:" : "[COMMENT] Peer Mention / Engagement:";
      const targetLabel = isTarget
        ? `<strong style="color:#38bdf8">@${escapeHtml(c.author)}</strong> on <a href="https://www.instagram.com/${escapeHtml(c.post_author)}/" target="_blank" rel="noopener noreferrer" style="color:#c084fc;font-weight:700">@${escapeHtml(c.post_author)}</a>'s post`
        : `<strong style="color:#c084fc">@${escapeHtml(c.author)}</strong> mentioned target on <a href="https://www.instagram.com/${escapeHtml(c.post_author)}/" target="_blank" rel="noopener noreferrer" style="color:#94a3b8">@${escapeHtml(c.post_author)}</a>'s post`;

      const link = c.post_url ? `<a href="${escapeHtml(c.post_url)}" target="_blank" rel="noopener noreferrer" style="color:#38bdf8;font-weight:600;font-size:0.65rem">[[VIEW POST]]</a>` : "";

      const postCap = c.post_caption ? `<div class="tagged-comment-post-caption">[CAPTION] "${escapeHtml(c.post_caption)}"</div>` : "";

      let thumbHtml = "";
      if (c.post_image) {
        const safeImg = escapeHtml(c.post_image);
        const safeTitle = escapeHtml(`Comment on @${c.post_author}'s post`);
        const safeSub = escapeHtml(`"${c.text}" — ${c.created_at_utc || ''}`);
        const safePostUrl = escapeHtml(c.post_url || '');
        thumbHtml = `
          <div class="tagged-comment-thumb" onclick="openImageLightbox('${safeImg}', '${safeTitle}', '${safeSub}', '${safePostUrl}', {})" title="Click to view post image">
            <img src="${safeImg}" alt="Post image" loading="lazy" referrerpolicy="no-referrer" onerror="this.parentElement.style.display='none'">
          </div>
        `;
      }

      return `
        <div class="tagged-comment-card ${bubbleClass}">
          ${thumbHtml}
          <div class="tagged-comment-body">
            <div class="tagged-comment-header">
              <span>${icon} ${targetLabel}</span>
              <div style="display:flex;align-items:center;gap:0.4rem">
                <span style="color:#64748b;font-size:0.65rem">${escapeHtml(c.created_at_utc || '')}</span>
                ${link}
              </div>
            </div>
            ${postCap}
            <div class="tagged-comment-quote">[QUOTE] "${escapeHtml(c.text)}"</div>
          </div>
        </div>
      `;
    }).join("");

    commentsHtml = `
      <div class="tagged-comments-section">
        <div style="font-size:0.75rem;color:#34d399;font-weight:700;margin-bottom:0.4rem">[COMMENTS] DISCOVERED TARGET COMMENTS & CONVERSATIONS (${minedComments.length} found):</div>
        <div class="tagged-comments-list">${cBubbles}</div>
      </div>
    `;
  }

  if (!statsHtml && !eventsHtml && !collabsHtml && !commentersHtml && !candidsHtml && !commentsHtml) {
    return;
  }

  card.innerHTML = `
    <div style="display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid rgba(168,85,247,0.3);padding-bottom:0.5rem;margin-bottom:0.65rem">
      <div style="display:flex;align-items:center;gap:0.5rem">
        <span class="tactical-tag">[COLLAB]</span>
        <span style="color:#c084fc;font-weight:800;font-size:0.88rem;letter-spacing:0.04em">INTERACTIVE ENGAGEMENT & TAGS</span>
      </div>
      <span class="hud-badge" style="font-size:0.68rem;padding:2px 7px;background:rgba(168,85,247,0.12);border:1px solid rgba(168,85,247,0.35);color:#c084fc;border-radius:3px">@${escapeHtml(uname)}</span>
    </div>
    ${statsHtml}
    ${eventsHtml}
    ${collabsHtml}
    ${commentersHtml}
    ${candidsHtml}
    ${commentsHtml}
    <div style="margin-top:0.7rem;font-size:0.72rem;color:var(--text-muted)">
      [NOTE] Click any collaborator, commenter handle, or candid to pivot and inspect deeper.
    </div>
  `;

  row.appendChild(avatar);
  row.appendChild(card);
  Dom.stream.appendChild(row);
  scrollBottom();
}

function appendChronoTimelineCard(data) {
  if (!data) return;
  const row = document.createElement("div");
  row.className = "message-row ai";

  const avatar = document.createElement("div");
  avatar.className = "message-avatar ai-avatar";
  avatar.textContent = "AR";

  const card = document.createElement("div");
  card.className = "chrono-timeline-card";

  const uname = data.username || "target";
  const posts = data.posts || [];
  const locHistory = data.location_history || [];
  const totalPosts = data.total_posts || posts.length;

  let movementHtml = "";
  if (locHistory.length > 0) {
    const locRows = locHistory.map(loc => {
      const mapBtn = loc.maps_url ? `<a href="${escapeHtml(loc.maps_url)}" target="_blank" rel="noopener noreferrer" style="color:var(--cyan);font-weight:700;margin-left:auto">[ [MAP] Maps ]</a>` : "";
      return `
        <div class="chrono-movement-item">
          <span style="color:#38bdf8;font-weight:600">[TIME] ${escapeHtml(loc.timestamp || 'N/A')}</span>
          <span style="color:#10b981;font-weight:700">[GEO] ${escapeHtml(loc.location || 'Unknown')}</span>
          ${mapBtn}
        </div>
      `;
    }).join("");

    movementHtml = `
      <div class="chrono-movement-ledger">
        <div style="font-size:0.72rem;color:var(--cyan);font-weight:700;margin-bottom:0.4rem">[CHRONO] CHRONOLOGICAL MOVEMENT LEDGER ('WHERE & WHEN'):</div>
        ${locRows}
      </div>
    `;
  }

  let postsHtml = "";
  if (posts.length > 0) {
    postsHtml = posts.map((p, idx) => {
      const rev = p.reverse_search || {};
      const locTag = p.location_name
        ? `<a href="${escapeHtml(p.maps_url || '#')}" target="_blank" rel="noopener noreferrer" class="chrono-loc-badge">[GEO] ${escapeHtml(p.location_name)}</a>`
        : "";
      const captionText = p.caption ? `<div class="chrono-caption">"${escapeHtml(p.caption)}"</div>` : "";
      const imgHtml = p.image_url
        ? `<img src="${escapeHtml(p.image_url)}" class="chrono-img-thumb" alt="Post photo" loading="lazy" onerror="this.style.display='none'">`
        : `<div class="chrono-img-thumb" style="display:flex;align-items:center;justify-content:center;color:var(--text-muted);font-size:0.75rem">[IMG]</div>`;

      let postCompanions = "";
      if (p.tagged_users && p.tagged_users.length > 0) {
        const cTags = p.tagged_users.map(u => `<a href="https://www.instagram.com/${escapeHtml(u)}/" target="_blank" rel="noopener noreferrer" class="highlight-companion-pill" style="border-color:rgba(0,217,255,0.3);color:#7dd3fc;background:rgba(0,217,255,0.08)">[NETWORK] @${escapeHtml(u)}</a>`).join(" ");
        postCompanions = `<div class="chrono-post-companions">${cTags}</div>`;
      }

      let postVisionBrief = "";
      if (p.vision) {
        const vb = p.vision.scene_brief || p.vision.visual_summary || "";
        if (vb) {
          postVisionBrief = `<div class="chrono-post-vision-brief">[SCENE RECON] <em>Analysis:</em> ${escapeHtml(vb)}</div>`;
        }
      }

      return `
        <div class="chrono-post-item">
          <div class="chrono-post-header">
            <div style="display:flex;align-items:center;gap:0.4rem">
              <span class="hud-badge" style="background:rgba(0,217,255,0.15);color:var(--cyan);font-size:0.68rem;padding:2px 5px">#${idx + 1}</span>
              <span class="chrono-time-badge">[TIME] ${escapeHtml(p.taken_at_utc || 'Unknown Date')}</span>
            </div>
            ${locTag}
          </div>
          <div class="chrono-post-body">
            ${imgHtml}
            <div class="chrono-post-details">
              ${captionText}
              ${postCompanions}
              ${postVisionBrief}
              <div class="chrono-eng-row">
                <span>[LIKES: ${escapeHtml(String(p.likes || 0))}]</span>
                <span>[COMMENTS: ${escapeHtml(String(p.comments || 0))}]</span>
                <a href="${escapeHtml(p.post_url || '#')}" target="_blank" rel="noopener noreferrer" style="color:var(--cyan);margin-left:auto;font-weight:600">[ [LINK] Direct Post ]</a>
              </div>
              <div class="post-rev-toolbar">
                <span class="post-rev-lbl">REVERSE SEARCH:</span>
                <a href="${escapeHtml(rev.google_lens || '#')}" target="_blank" rel="noopener noreferrer" class="post-rev-btn rev-btn-lens" title="Search via Google Lens">[LENS]</a>
                <a href="${escapeHtml(rev.yandex_images || '#')}" target="_blank" rel="noopener noreferrer" class="post-rev-btn rev-btn-yandex" title="Search via Yandex Visual">[YDX] Yandex</a>
                <a href="${escapeHtml(rev.bing_visual || '#')}" target="_blank" rel="noopener noreferrer" class="post-rev-btn rev-btn-bing" title="Search via Bing Visual">[BING] Bing</a>
                <a href="${escapeHtml(rev.tineye || '#')}" target="_blank" rel="noopener noreferrer" class="post-rev-btn rev-btn-tineye" title="Search via TinEye">[TINEYE] TinEye</a>
              </div>
            </div>
          </div>
        </div>
      `;
    }).join("");
  } else {
    postsHtml = `<div style="font-size:0.75rem;color:var(--text-muted);padding:0.5rem">No public posts found or account is private.</div>`;
  }

  card.innerHTML = `
    <div style="display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid rgba(0,217,255,0.3);padding-bottom:0.5rem;margin-bottom:0.65rem">
      <div style="display:flex;align-items:center;gap:0.5rem">
        <span class="tactical-tag">[GEO]</span>
        <span style="color:var(--cyan);font-weight:800;font-size:0.88rem;letter-spacing:0.04em">CHRONO-LOCATION & MOVEMENT TIMELINE</span>
      </div>
      <span class="hud-badge" style="font-size:0.68rem;padding:2px 7px;background:rgba(0,217,255,0.12);border:1px solid rgba(0,217,255,0.35);color:var(--cyan);border-radius:3px">@${escapeHtml(uname)} (${totalPosts} posts)</span>
    </div>
    <div style="margin-bottom:0.75rem;padding:0.6rem 0.85rem;background:rgba(56,189,248,0.12);border:1px solid rgba(56,189,248,0.3);border-radius:6px;display:flex;align-items:center;justify-content:space-between;gap:0.5rem;">
      <div>
        <div style="font-weight:700;color:#38bdf8;font-size:0.82rem;">[MAP] Geotag & Movement Analytics Ready</div>
        <div style="font-size:0.7rem;color:var(--text-muted);">Pins & flight vectors plotted on Leaflet map in the right panel</div>
      </div>
      <button onclick="switchIntelTab('map')" style="padding:0.35rem 0.75rem;background:#0ea5e9;color:#fff;border:none;border-radius:4px;font-weight:700;font-size:0.75rem;cursor:pointer;white-space:nowrap;">[ OPEN LIVE MAP >> ]</button>
    </div>
    ${movementHtml}
    <div style="font-size:0.72rem;color:var(--text-muted);font-weight:700;margin-top:0.5rem;margin-bottom:0.3rem">[MEDIA] INDIVIDUAL POST IMAGES & 1-CLICK REVERSE SEARCH:</div>
    <div class="chrono-posts-grid">
      ${postsHtml}
    </div>
  `;

  row.appendChild(avatar);
  row.appendChild(card);
  Dom.stream.appendChild(row);
  scrollBottom();
}

function appendStoryHighlightsCard(data) {
  if (!data) return;
  const uname = data.username || "target";
  const highlights = data.highlights || [];
  const interests = data.inferred_interests || [];
  const totalCount = data.total_highlights || highlights.length;
  const totalStoryItems = data.total_story_items || 0;
  const companions = data.tagged_companions || [];
  const storyItems = data.story_items || [];

  if (totalCount === 0 && storyItems.length === 0 && interests.length === 0 && companions.length === 0) {
    return; // Don't append empty card if target has no highlights
  }

  const row = document.createElement("div");
  row.className = "message-row ai";

  const avatar = document.createElement("div");
  avatar.className = "message-avatar ai-avatar";
  avatar.textContent = "AR";

  const card = document.createElement("div");
  card.className = "highlights-intelligence-card";

  let interestsHtml = "";
  if (interests.length > 0) {
    const chips = interests.map(i => `<span class="highlight-interest-chip">[TAGGED] ${escapeHtml(i)}</span>`).join(" ");
    interestsHtml = `
      <div style="margin-top:0.75rem">
        <div style="font-size:0.72rem;color:#fda4af;font-weight:700;margin-bottom:0.35rem">[INTEL] INFERRED LIFESTYLE & INTERESTS (FROM HIGHLIGHT CLUSTERS):</div>
        <div class="highlight-interests-row">${chips}</div>
      </div>
    `;
  }

  let companionsHtml = "";
  if (companions.length > 0) {
    const cPills = companions.map(c => {
      const hNames = (c.highlights || []).map(h => `"${h}"`).join(", ");
      const nameText = c.full_name ? ` (${c.full_name})` : "";
      return `<a href="${escapeHtml(c.profile_url || '#')}" target="_blank" rel="noopener noreferrer" class="highlight-companion-pill">[USER] @${escapeHtml(c.username)}${escapeHtml(nameText)} <span style="opacity:0.75">(${c.count}x in ${escapeHtml(hNames)})</span></a>`;
    }).join(" ");
    companionsHtml = `
      <div class="highlight-companions-section">
        <div style="font-size:0.72rem;color:#f43f5e;font-weight:700;margin-bottom:0.35rem">[NETWORK] IDENTIFIED COMPANIONS MET & TAGGED IN STORIES:</div>
        <div class="highlight-companions-row">${cPills}</div>
      </div>
    `;
  }

  let itemsHtml = "";
  if (storyItems.length > 0) {
    const frameCards = storyItems.slice(0, 16).map((it, idx) => {
      const rev = it.reverse_search || {};
      const vidBadge = it.is_video ? `<span class="highlight-frame-vid-badge">[VIDEO]</span>` : "";
      const imgTag = it.image_url
        ? `<img src="${escapeHtml(it.image_url)}" class="highlight-frame-thumb-img" alt="Story frame" loading="lazy" onerror="this.style.display='none'">`
        : `<span class="tactical-tag">[FRAME]</span>`;

      let metCompanions = "";
      if (it.tagged_companions && it.tagged_companions.length > 0) {
        const compTags = it.tagged_companions.map(tc => `<a href="${escapeHtml(tc.profile_url || '#')}" target="_blank" rel="noopener noreferrer" style="color:#fb7185;font-weight:700">@${escapeHtml(tc.username)}</a>`).join(", ");
        metCompanions = `<div style="color:#cbd5e1;font-size:0.7rem">[NETWORK] <strong>Met / Tagged:</strong> ${compTags}</div>`;
      }

      let locTag = "";
      if (it.location_name) {
        locTag = `<a href="${escapeHtml(it.maps_url || '#')}" target="_blank" rel="noopener noreferrer" class="highlight-frame-loc">[GEO] ${escapeHtml(it.location_name)}</a>`;
      } else if (it.inferred_setting) {
        locTag = `<span class="highlight-frame-loc" style="color:#a7f3d0">[GEO] ${escapeHtml(it.inferred_setting)}</span>`;
      }

      let aiBrief = "";
      if (it.vision) {
        const v = it.vision;
        const briefText = v.scene_brief || v.visual_summary || "";
        if (briefText) {
          aiBrief = `<div class="highlight-frame-brief">[SCENE RECON] <em>Analysis:</em> ${escapeHtml(briefText)}</div>`;
        }
        if (v.attire_and_style && v.attire_and_style !== "Casual attire") {
          aiBrief += `<div style="color:#94a3b8;font-size:0.68rem;margin-top:2px">[ATTIRE] <em>Style:</em> ${escapeHtml(v.attire_and_style)}</div>`;
        }
        if (v.ocr_text && v.ocr_text.length > 0) {
          aiBrief += `<div style="color:#e2e8f0;font-size:0.68rem;margin-top:2px">[OCR] <em>Text:</em> <code>${escapeHtml(v.ocr_text.slice(0, 4).join(', '))}</code></div>`;
        }
      }

      let revBar = "";
      if (rev.google_lens && rev.google_lens !== "#") {
        revBar = `
          <div style="display:flex;gap:4px;margin-top:auto">
            <a href="${escapeHtml(rev.google_lens)}" target="_blank" rel="noopener noreferrer" class="hl-rev-btn lens" style="font-size:0.62rem;padding:2px 6px">[LENS]</a>
            <a href="${escapeHtml(rev.yandex_images)}" target="_blank" rel="noopener noreferrer" class="hl-rev-btn yandex" style="font-size:0.62rem;padding:2px 6px">[YDX] Yandex</a>
            <a href="${escapeHtml(rev.bing_visual)}" target="_blank" rel="noopener noreferrer" class="hl-rev-btn bing" style="font-size:0.62rem;padding:2px 6px">[BING] Bing</a>
          </div>
        `;
      }

      return `
        <div class="highlight-frame-card">
          <div class="highlight-frame-thumb-box">
            ${imgTag}
            ${vidBadge}
          </div>
          <div class="highlight-frame-content">
            <div class="highlight-frame-header">
              <span class="highlight-frame-date">[TIME] ${escapeHtml(it.taken_at_utc || 'N/A')} ([COLLECTION] ${escapeHtml(it.highlight_title || 'Story')})</span>
              ${locTag}
            </div>
            ${metCompanions}
            ${aiBrief}
            ${revBar}
          </div>
        </div>
      `;
    }).join("");

    itemsHtml = `
      <div class="highlight-frames-container">
        <div style="font-size:0.72rem;color:#fb7185;font-weight:700;margin-bottom:0.35rem">[MEDIA] GRANULAR STORY FRAMES & MULTIMODAL FORENSICS (${totalStoryItems || storyItems.length} frames):</div>
        <div class="highlight-frames-grid">
          ${frameCards}
        </div>
      </div>
    `;
  }

  let trayHtml = "";
  if (highlights.length > 0) {
    trayHtml = highlights.map(hl => {
      const coverImg = hl.cover_url
        ? `<img src="${escapeHtml(hl.cover_url)}" class="highlight-cover-img" alt="${escapeHtml(hl.title || '')}" loading="lazy" onerror="this.style.display='none'">`
        : `<span class="highlight-fallback-icon">[FRAME]</span>`;
      const title = hl.title || "Story";
      const count = hl.media_count || (hl.items ? hl.items.length : 1);
      const cat = (hl.categories && hl.categories[0]) || hl.category || "Lifestyle";
      const rev = hl.reverse_search || {};

      let revHtml = "";
      if (rev.google_lens && rev.google_lens !== "#") {
        revHtml = `
          <div class="highlight-rev-bar" onclick="event.stopPropagation()">
            <a href="${escapeHtml(rev.google_lens)}" target="_blank" rel="noopener noreferrer" class="hl-rev-btn lens" title="Google Lens Reverse Search">[LENS]</a>
            <a href="${escapeHtml(rev.yandex_images)}" target="_blank" rel="noopener noreferrer" class="hl-rev-btn yandex" title="Yandex Visual Search">[YDX]</a>
            <a href="${escapeHtml(rev.bing_visual)}" target="_blank" rel="noopener noreferrer" class="hl-rev-btn bing" title="Bing Visual Search">[BING] Bing</a>
            <a href="${escapeHtml(rev.tineye)}" target="_blank" rel="noopener noreferrer" class="hl-rev-btn tineye" title="TinEye Reverse Search">[TIN]</a>
          </div>
        `;
      }

      return `
        <div class="highlight-circle-item" onclick="if(Dom.textarea){Dom.textarea.value='Investigate target highlight &quot;${escapeHtml(title)}&quot; and related activities';Dom.textarea.focus();}" title="Click to investigate: ${escapeHtml(title)}">
          <div class="highlight-ring">
            <div class="highlight-inner">
              ${coverImg}
            </div>
          </div>
          <div class="highlight-title">${escapeHtml(title)}</div>
          <div class="highlight-badge-count">${count} stories</div>
          <div class="highlight-category-tag">${escapeHtml(cat)}</div>
          ${revHtml}
        </div>
      `;
    }).join("");
  } else {
    trayHtml = `<div style="font-size:0.75rem;color:var(--text-muted);padding:0.5rem">No public story highlights available for this profile.</div>`;
  }

  card.innerHTML = `
    <div style="display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid rgba(244,63,94,0.3);padding-bottom:0.5rem;margin-bottom:0.65rem">
      <div style="display:flex;align-items:center;gap:0.5rem">
        <span class="tactical-tag">[HIGHLIGHTS]</span>
        <span style="color:#fb7185;font-weight:800;font-size:0.88rem;letter-spacing:0.04em">STORY HIGHLIGHTS & GRANULAR FORENSICS</span>
      </div>
      <span class="hud-badge" style="font-size:0.68rem;padding:2px 7px;background:rgba(244,63,94,0.12);border:1px solid rgba(244,63,94,0.35);color:#fb7185;border-radius:3px">@${escapeHtml(uname)} (${totalCount} highlights, ${totalStoryItems} frames)</span>
    </div>
    <div style="font-size:0.72rem;color:var(--text-muted);font-weight:700;margin-bottom:0.2rem">[MEDIA] STORY HIGHLIGHT COLLECTIONS & 1-CLICK REVERSE SEARCH:</div>
    <div class="highlights-tray">
      ${trayHtml}
    </div>
    ${companionsHtml}
    ${itemsHtml}
    ${interestsHtml}
    <div style="margin-top:0.7rem;font-size:0.72rem;color:var(--text-muted)">
      [NOTE] Click any story highlight to investigate, or use the 1-click reverse search buttons below each cover & frame to trace origins.
    </div>
  `;

  row.appendChild(avatar);
  row.appendChild(card);
  Dom.stream.appendChild(row);
  scrollBottom();
}

// ────────────────────────────────────────────────────────────────
// Utility helpers
// ────────────────────────────────────────────────────────────────
async function postJson(url, body, opts = {}) {
  const signal = opts.noAbort ? undefined : (opts.signal || (State.abortController ? State.abortController.signal : undefined));
  return fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
}

function removeElement(id) {
  const el = document.getElementById(id);
  if (!el) return;
  if (typeof el._cleanupThinking === "function") {
    el._cleanupThinking();
  }
  if (State.activeFlightAudio) {
    try {
      State.activeFlightAudio.pause();
      State.activeFlightAudio.currentTime = 0;
    } catch (_) {}
    State.activeFlightAudio = null;
  }
  const thinkingCard = el.querySelector(".og-thinking-card");
  if (thinkingCard && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    const startHeight = el.offsetHeight;
    el.style.height = `${startHeight}px`;
    el.style.overflow = "hidden";
    el.style.transition = "height 160ms var(--ease-out), opacity 140ms var(--ease-out), margin 160ms var(--ease-out)";
    thinkingCard.classList.add("thinking-exit");
    requestAnimationFrame(() => {
      el.style.height = "0px";
      el.style.marginTop = "0px";
      el.style.marginBottom = "0px";
      el.style.opacity = "0";
    });
    setTimeout(() => {
      if (el.parentNode) el.remove();
    }, 170);
  } else {
    el.remove();
  }
}

function scrollBottom() {
  Dom.stream.scrollTop = Dom.stream.scrollHeight;
}

function formatBytes(bytes) {
  if (bytes < 1024) return bytes + " B";
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
  return (bytes / (1024 * 1024)).toFixed(1) + " MB";
}

function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  try {
    if (typeof str !== "string") {
      if (typeof str === "object") {
        const json = JSON.stringify(str);
        str = typeof json === "string" ? json : String(str);
      } else {
        str = String(str);
      }
    }
  } catch (_) {
    str = String(str || "");
  }
  if (typeof str !== "string") {
    str = String(str || "");
  }
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function openImageLightbox(imageUrl, title, subtitle, postUrl, reverseSearch) {
  if (!imageUrl) return;
  const existing = document.getElementById("osint-lightbox-modal-root");
  if (existing) existing.remove();

  const rev = reverseSearch || {};
  let revLinks = "";
  if (postUrl && postUrl !== "#") {
    revLinks += `<a href="${escapeHtml(postUrl)}" target="_blank" rel="noopener noreferrer" class="hl-rev-btn" style="background:#2563eb;color:#fff;padding:6px 12px;font-size:0.75rem;border-radius:4px;text-decoration:none">[IG] Open on Instagram</a>`;
  }
  if (rev.google_lens && rev.google_lens !== "#") {
    revLinks += `<a href="${escapeHtml(rev.google_lens)}" target="_blank" rel="noopener noreferrer" class="hl-rev-btn lens" style="padding:6px 12px;font-size:0.75rem">[LENS] Google Lens</a>`;
  }
  if (rev.yandex_images && rev.yandex_images !== "#") {
    revLinks += `<a href="${escapeHtml(rev.yandex_images)}" target="_blank" rel="noopener noreferrer" class="hl-rev-btn yandex" style="padding:6px 12px;font-size:0.75rem">[YDX] Yandex</a>`;
  }
  if (rev.bing_visual && rev.bing_visual !== "#") {
    revLinks += `<a href="${escapeHtml(rev.bing_visual)}" target="_blank" rel="noopener noreferrer" class="hl-rev-btn bing" style="padding:6px 12px;font-size:0.75rem">[BING] Bing</a>`;
  }

  const root = document.createElement("div");
  root.id = "osint-lightbox-modal-root";
  root.className = "osint-lightbox-overlay";
  root.innerHTML = `
    <div class="osint-lightbox-modal">
      <div class="osint-lightbox-header">
        <div>
          <div class="osint-lightbox-title">${escapeHtml(title || 'Media Inspection')}</div>
          <div class="osint-lightbox-subtitle">${escapeHtml(subtitle || '')}</div>
        </div>
        <button type="button" class="osint-lightbox-close" onclick="closeImageLightbox()">&times;</button>
      </div>
      <div class="osint-lightbox-body">
        <img src="${escapeHtml(imageUrl)}" class="osint-lightbox-img" alt="Enlarged Post Photo" referrerpolicy="no-referrer">
      </div>
      <div class="osint-lightbox-footer">
        ${revLinks}
      </div>
    </div>
  `;

  root.addEventListener("click", (e) => {
    if (e.target === root) closeImageLightbox();
  });

  const onKey = (e) => {
    if (e.key === "Escape") {
      closeImageLightbox();
      window.removeEventListener("keydown", onKey);
    }
  };
  window.addEventListener("keydown", onKey);

  document.body.appendChild(root);
}

function closeImageLightbox() {
  const el = document.getElementById("osint-lightbox-modal-root");
  if (el) el.remove();
}

function renderMarkdown(text) {
  if (!text) return "";
  if (typeof text !== "string") {
    if (typeof text === "object") {
      try {
        text = "```json\n" + JSON.stringify(text, null, 2) + "\n```";
      } catch (_) {
        text = String(text);
      }
    } else {
      text = String(text);
    }
  }
  let html = "";
  if (typeof marked !== "undefined" && typeof marked.parse === "function") {
    try {
      html = marked.parse(text, { breaks: true, gfm: true });
    } catch (e) {
      console.warn("marked.parse error, falling back:", e);
    }
  }
  if (!html) {
    let s = String(escapeHtml(text) || "");
    // Convert linked image [![Alt](img)](link)
    s = s.replace(/\[!\[([^\]]*)\]\((https?:\/\/[^\s)]+)\)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$3" target="_blank" rel="noopener noreferrer"><img src="$2" alt="$1" class="message-bubble-img" loading="lazy" referrerpolicy="no-referrer" onclick="openImageLightbox(\'$2\', \'$1\', \'\', \'$3\', {})" title="Click to enlarge"></a>');
    // Convert plain image ![Alt](img)
    s = s.replace(/!\[([^\]]*)\]\((https?:\/\/[^\s)]+)\)/g, '<img src="$2" alt="$1" class="message-bubble-img" loading="lazy" referrerpolicy="no-referrer" onclick="openImageLightbox(\'$2\', \'$1\', \'\', \'\', {})" title="Click to enlarge">');
    // Convert links [Text](url)
    s = s.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
    s = s.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
    s = s.replace(/\*(.+?)\*/g, "<em>$1</em>");
    s = s.replace(/`([^`]+)`/g, "<code>$1</code>");
    s = s.replace(/\n/g, "<br>");
    html = s;
  } else {
    // Post-process marked output to ensure referrerpolicy and lightbox click handlers on imgs
    html = html.replace(/<img\s+([^>]*?)src="([^"]+)"([^>]*?)>/gi, (match, p1, src, p2) => {
      return `<img ${p1}src="${src}"${p2} class="message-bubble-img" loading="lazy" referrerpolicy="no-referrer" onclick="openImageLightbox('${src}', 'Image Preview', '', '', {})" title="Click to enlarge">`;
    });
  }
  return html;
}

function statusIcon(status) {
  const icons = {
    complete: "[OK]",
    done: "[OK]",
    success: "[OK]",
    running: '<span class="activity-spinner"></span>',
    warning: "[WARN]",
    blocked: "[BLOCKED]",
    idle: "•"
  };
  return icons[status] || "•";
}

function badgeStyle(status) {
  const styles = {
    complete: "background:var(--emerald-dim);color:var(--emerald)",
    done:     "background:var(--emerald-dim);color:var(--emerald)",
    success:  "background:var(--emerald-dim);color:var(--emerald)",
    running:  "background:var(--cyan-dim);color:var(--cyan)",
    warning:  "background:var(--amber-dim);color:var(--amber)",
    blocked:  "background:var(--red-dim);color:var(--red)",
    idle:     "background:var(--slate-dim);color:var(--text-muted)",
  };
  return styles[status] || styles.idle;
}

// ── Instagram Session Modal Controller ──────────────────────────────────────────

function openInstagramSessionModal() {
  let modal = document.getElementById("ig-session-modal");
  if (!modal) {
    modal = document.createElement("div");
    modal.id = "ig-session-modal";
    modal.className = "session-modal-backdrop";
    modal.innerHTML = `
      <div class="session-modal-card" style="max-width:560px;width:94%">
        <div class="session-modal-header">
          <div style="display:flex;align-items:center;gap:0.5rem">
            <span class="tactical-tag">[AUTH]</span>
            <span style="font-weight:700;font-size:0.95rem;color:var(--text-primary)">Safe Instagram Collector & Session Bridge</span>
          </div>
          <button type="button" class="session-modal-close" onclick="closeInstagramSessionModal()">[X]</button>
        </div>
        <div style="display:flex;gap:0.4rem;padding:0.6rem 1rem 0;border-bottom:1px solid var(--border)">
          <button type="button" id="ig-tab-btn-safe" onclick="switchIgModalTab('safe')" style="padding:0.45rem 0.85rem;font-size:0.78rem;font-weight:700;border:none;border-bottom:2px solid #10b981;background:transparent;color:#10b981;cursor:pointer">[BAN-PROOF] Safe Browser Collector (Ban-Proof)</button>
          <button type="button" id="ig-tab-btn-cookie" onclick="switchIgModalTab('cookie')" style="padding:0.45rem 0.85rem;font-size:0.78rem;font-weight:600;border:none;border-bottom:2px solid transparent;background:transparent;color:var(--text-muted);cursor:pointer">[KEY] Legacy Session Cookie</button>
        </div>
        <div class="session-modal-body" id="ig-tab-safe">
          <div style="background:rgba(56,189,248,0.08);border:1px solid rgba(56,189,248,0.35);border-radius:8px;padding:0.75rem;margin-bottom:0.85rem">
            <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:0.45rem">
              <span style="font-size:0.8rem;font-weight:800;color:#38bdf8">[STEALTH] Auto Browser Scan (Playwright)</span>
              <span id="ig-modal-health-badge" style="font-size:0.7rem;font-weight:700;color:#10b981">[SEC] Checking health...</span>
            </div>
            <p style="font-size:0.73rem;color:var(--text-secondary);margin:0 0 0.55rem;line-height:1.4">
              Uses headless Chrome + saved burner <code>sessionid</code> + automatic cooldown timer for 100% hands-free deep extraction (Posts, Tagged, Comments, Following, Chrono-Rhythm).
            </p>
            <div style="display:flex;gap:0.45rem">
              <input type="text" id="ig-auto-target-input" placeholder="Target username e.g. elonmusk" style="flex:1;padding:0.45rem 0.65rem;font-size:0.8rem;border:1px solid var(--border);border-radius:6px;background:var(--bg-card);color:var(--text-primary);outline:none">
              <button type="button" id="ig-auto-scan-btn" onclick="runAutoStealthIgScan()" style="padding:0.45rem 0.9rem;font-size:0.78rem;font-weight:700;border:none;border-radius:6px;background:#38bdf8;color:#0b1220;cursor:pointer;white-space:nowrap">[RUN] Launch Scan</button>
            </div>
            <div id="ig-auto-scan-status" style="font-size:0.75rem;margin-top:0.45rem;display:none"></div>
          </div>
          <p style="font-size:0.78rem;color:var(--text-secondary);margin-bottom:0.65rem;line-height:1.45">
            Aapke logged-in Chrome browser ke andar se hi gently <b>Following, Tagged Posts, Highlights &amp; Comments</b> collect karta hai (Real Chrome TLS + Home IP + Auto Circuit Breaker = <b>Near-Zero Ban Risk</b>).
          </p>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:0.5rem;margin-bottom:0.7rem">
            <label style="font-size:0.72rem;color:var(--text-muted)">
              Following Pages (25/page):
              <input type="number" id="ig-cap-pages" value="6" min="1" max="20" style="width:100%;margin-top:0.2rem;padding:0.35rem 0.5rem;border:1px solid var(--border);border-radius:4px;background:var(--bg-card);color:var(--text-primary);font-size:0.78rem">
            </label>
            <label style="font-size:0.72rem;color:var(--text-muted)">
              Max Comment Posts:
              <input type="number" id="ig-cap-comments" value="8" min="1" max="20" style="width:100%;margin-top:0.2rem;padding:0.35rem 0.5rem;border:1px solid var(--border);border-radius:4px;background:var(--bg-card);color:var(--text-primary);font-size:0.78rem">
            </label>
          </div>
          <div style="background:var(--bg-secondary, rgba(0,0,0,0.2));border:1px solid var(--border);border-radius:6px;padding:0.6rem 0.75rem;font-size:0.74rem;color:var(--text-muted);margin-bottom:0.75rem;line-height:1.45">
            <b>Kaise Use Karein (2 Easy Options):</b><br>
            1. <b>Console Method:</b> <code>instagram.com/target_handle</code> kholein → Neeche <b>Copy Collector Script</b> click karein → IG tab me <code>Cmd+Opt+J</code> (Console) me paste + Enter karein. Done hote hi JSON auto-copy hoga.<br>
            2. <b>1-Click Extension:</b> Repo ka <code>extension/</code> folder Chrome me load karein (<i>Load unpacked</i>) to auto-sync bina copy-paste ke!
          </div>
          <div style="display:flex;gap:0.5rem;margin-bottom:0.75rem">
            <button type="button" id="ig-copy-snippet-btn" onclick="copySafeCollectorSnippet()" style="flex:1;padding:0.5rem 0.75rem;font-size:0.78rem;font-weight:700;border:1px solid rgba(16,185,129,0.45);border-radius:6px;background:rgba(16,185,129,0.12);color:#10b981;cursor:pointer">[CLIP] Copy Safe Collector Script</button>
            <button type="button" onclick="pasteFromClipboardToCollector()" style="padding:0.5rem 0.75rem;font-size:0.78rem;font-weight:600;border:1px solid var(--border);border-radius:6px;background:transparent;color:var(--text-secondary);cursor:pointer">[EXPORT] Paste Clipboard</button>
          </div>
          <textarea id="ig-collector-json-input" rows="4" placeholder='Collector complete hone ke baad JSON yahan paste karein {"username": "...", "following": [...], ...}' style="width:100%;box-sizing:border-box;padding:0.55rem 0.7rem;font-size:0.76rem;font-family:var(--font-mono);border:1px solid var(--border);border-radius:6px;background:var(--bg-card);color:var(--text-primary);outline:none;margin-bottom:0.65rem;resize:vertical"></textarea>
          <div id="ig-collector-status" style="font-size:0.78rem;margin-bottom:0.65rem;display:none"></div>
          <div style="display:flex;justify-content:flex-end;gap:0.5rem">
            <button type="button" class="btn-cancel" onclick="closeInstagramSessionModal()" style="padding:0.45rem 0.85rem;font-size:0.78rem;border:1px solid var(--border);border-radius:5px;background:transparent;color:var(--text-secondary);cursor:pointer">Cancel</button>
            <button type="button" onclick="submitCollectorJson()" style="padding:0.45rem 1rem;font-size:0.78rem;font-weight:700;border:none;border-radius:5px;background:#10b981;color:#0f172a;cursor:pointer">[ANALYZE &amp; RENDER INTEL]</button>
          </div>
        </div>
        <div class="session-modal-body" id="ig-tab-cookie" style="display:none">
          <p style="font-size:0.78rem;color:#fbbf24;margin-bottom:0.65rem;line-height:1.4">
            <b>[CAUTION]:</b> Server-side <code>sessionid</code> queries par Meta aggressive rate-limiting/checkpoint laga sakta hai. Ban se bachne ke liye <b>Safe Browser Collector</b> tab recommend kiya jata hai.
          </p>
          <div style="background:var(--bg-secondary, rgba(0,0,0,0.2));border:1px solid var(--border);border-radius:6px;padding:0.6rem 0.8rem;font-size:0.75rem;color:var(--text-muted);margin-bottom:0.85rem;line-height:1.4">
            <b>3 Easy Steps:</b><br>
            1. Chrome/Safari mein <code>instagram.com</code> open karein.<br>
            2. <code>F12</code> → <b>Application</b> → <b>Cookies</b> → <code>instagram.com</code>.<br>
            3. <code>sessionid</code> copy karke neeche paste karein.
          </div>
          <input type="text" id="ig-session-input" placeholder="Paste sessionid cookie e.g. 123456789%3AabcXYZ..." style="width:100%;box-sizing:border-box;padding:0.6rem 0.75rem;font-size:0.82rem;font-family:var(--font-mono);border:1px solid var(--border);border-radius:6px;background:var(--bg-card);color:var(--text-primary);outline:none;margin-bottom:0.85rem">
          <div id="ig-session-status" style="font-size:0.78rem;margin-bottom:0.75rem;display:none"></div>
          <div style="display:flex;align-items:center;justify-content:flex-end;gap:0.5rem">
            <button type="button" class="btn-cancel" onclick="closeInstagramSessionModal()" style="padding:0.45rem 0.85rem;font-size:0.78rem;border:1px solid var(--border);border-radius:5px;background:transparent;color:var(--text-secondary);cursor:pointer">Cancel</button>
            <button type="button" class="btn-save-session" onclick="submitInstagramSession()" style="padding:0.45rem 1rem;font-size:0.78rem;font-weight:700;border:none;border-radius:5px;background:var(--cyan, #00d9ff);color:#0f172a;cursor:pointer">Save &amp; Connect</button>
          </div>
        </div>
      </div>
    `;
    document.body.appendChild(modal);
  }
  modal.style.display = "flex";
}

function switchIgModalTab(tab) {
  const safeBody = document.getElementById("ig-tab-safe");
  const cookieBody = document.getElementById("ig-tab-cookie");
  const safeBtn = document.getElementById("ig-tab-btn-safe");
  const cookieBtn = document.getElementById("ig-tab-btn-cookie");
  if (!safeBody || !cookieBody) return;
  if (tab === "cookie") {
    safeBody.style.display = "none";
    cookieBody.style.display = "block";
    if (safeBtn) { safeBtn.style.borderBottomColor = "transparent"; safeBtn.style.color = "var(--text-muted)"; }
    if (cookieBtn) { cookieBtn.style.borderBottomColor = "var(--cyan, #00d9ff)"; cookieBtn.style.color = "var(--cyan, #00d9ff)"; }
  } else {
    safeBody.style.display = "block";
    cookieBody.style.display = "none";
    if (safeBtn) { safeBtn.style.borderBottomColor = "#10b981"; safeBtn.style.color = "#10b981"; }
    if (cookieBtn) { cookieBtn.style.borderBottomColor = "transparent"; cookieBtn.style.color = "var(--text-muted)"; }
  }
}

async function copySafeCollectorSnippet() {
  const btn = document.getElementById("ig-copy-snippet-btn");
  const statusEl = document.getElementById("ig-collector-status");
  const pages = Math.max(1, Math.min(20, parseInt(document.getElementById("ig-cap-pages")?.value || "6", 10) || 6));
  const cmtPosts = Math.max(1, Math.min(20, parseInt(document.getElementById("ig-cap-comments")?.value || "8", 10) || 8));

  try {
    const resp = await fetch("/static/js/ig_safe_collector.js?v=1");
    if (!resp.ok) throw new Error("Failed to load collector script");
    const scriptBody = await resp.text();
    const snippet = `window.__OSINTGPT_COLLECTOR_CONFIG__ = { maxFollowingPages: ${pages}, maxCommentPosts: ${cmtPosts} };\n${scriptBody}`;
    await navigator.clipboard.writeText(snippet);
    if (btn) btn.textContent = "[OK] Script Copied! Paste in IG Console";
    if (statusEl) {
      statusEl.style.display = "block";
      statusEl.style.color = "#10b981";
      statusEl.textContent = "[OK] Collector script copied! Ab Instagram profile tab ke Console me paste karein.";
    }
    setTimeout(() => { if (btn) btn.textContent = "[CLIP] Copy Safe Collector Script"; }, 3000);
  } catch (err) {
    if (statusEl) {
      statusEl.style.display = "block";
      statusEl.style.color = "var(--red, #ef4444)";
      statusEl.textContent = "[FAIL] Copy failed: " + err.message;
    }
  }
}

async function pasteFromClipboardToCollector() {
  const ta = document.getElementById("ig-collector-json-input");
  const statusEl = document.getElementById("ig-collector-status");
  try {
    const txt = await navigator.clipboard.readText();
    if (ta && txt) ta.value = txt;
  } catch (err) {
    if (statusEl) {
      statusEl.style.display = "block";
      statusEl.style.color = "#fbbf24";
      statusEl.textContent = "[CAUTION] Clipboard read permission denied — box me manually Cmd+V / Ctrl+V karein.";
    }
  }
}

async function submitCollectorJson() {
  const ta = document.getElementById("ig-collector-json-input");
  const statusEl = document.getElementById("ig-collector-status");
  if (!ta || !ta.value.trim()) return;

  let parsed;
  try {
    parsed = JSON.parse(ta.value.trim());
  } catch (e) {
    if (statusEl) {
      statusEl.style.display = "block";
      statusEl.style.color = "var(--red, #ef4444)";
      statusEl.textContent = "[FAIL] Invalid JSON. Make sure you pasted the complete output from the Safe Collector.";
    }
    return;
  }

  if (statusEl) {
    statusEl.style.display = "block";
    statusEl.style.color = "var(--cyan)";
    statusEl.textContent = "⏳ Running AI Persona, Vision Forensics & Network Graph enrichment...";
  }

  try {
    const res = await fetch("/api/chat/ingest-ig-collector", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        collector_data: parsed,
        conversation_id: State.conversationId || null,
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Ingestion failed");

    if (data.conversation_id) {
      State.conversationId = data.conversation_id;
      try {
        window.history.replaceState(null, "", `/chat?c=${data.conversation_id}`);
        loadConversationsList();
      } catch (_) {}
    }
    if (Dom.welcomeState) Dom.welcomeState.style.display = "none";

    closeInstagramSessionModal();
    await handleServerResponse(data);
  } catch (err) {
    if (statusEl) {
      statusEl.style.display = "block";
      statusEl.style.color = "var(--red, #ef4444)";
      statusEl.textContent = "[FAIL] Error: " + err.message;
    }
  }
}

function closeInstagramSessionModal() {
  const modal = document.getElementById("ig-session-modal");
  if (modal) modal.style.display = "none";
}

async function submitInstagramSession() {
  const inp = document.getElementById("ig-session-input");
  const statusEl = document.getElementById("ig-session-status");
  if (!inp || !inp.value.trim()) return;

  const val = inp.value.trim();
  if (statusEl) {
    statusEl.style.display = "block";
    statusEl.style.color = "var(--cyan)";
    statusEl.textContent = "⏳ Saving and verifying session with Instagram...";
  }

  try {
    const res = await fetch("/api/chat/set-instagram-session", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: val,
        conversation_id: State.conversationId || null,
      })
    });
    const data = await res.json();
    if (res.ok) {
      if (statusEl) {
        statusEl.style.color = "var(--emerald, #10b981)";
        statusEl.textContent = "[OK] Connected! Authenticated with Instagram.";
      }
      setTimeout(() => {
        closeInstagramSessionModal();
        if (data.message) {
          appendMessage("ai", data.message);
        }
        if (data.social_graph) {
          appendSocialGraphCard(data.social_graph);
        }
        if (data.interest_profile) {
          appendInterestCard(data.interest_profile);
        }
        if (data.closest_friends && data.closest_friends.length > 0) {
          appendClosestFriendsCard(data.closest_friends);
        }
        if (data.chrono_rhythm && data.chrono_rhythm.total_posts_analyzed > 0) {
          appendChronoRhythmCard(data.chrono_rhythm);
        }
      }, 700);
    } else {
      if (statusEl) {
        statusEl.style.color = "var(--red, #ef4444)";
        statusEl.textContent = "[FAIL] " + (data.detail || "Failed to save session");
      }
    }
  } catch (err) {
    if (statusEl) {
      statusEl.style.color = "var(--red, #ef4444)";
      statusEl.textContent = "[FAIL] Network error: " + err.message;
    }
  }
}

window.openInstagramSessionModal = openInstagramSessionModal;
window.closeInstagramSessionModal = closeInstagramSessionModal;
window.submitInstagramSession = submitInstagramSession;
window.switchIgModalTab = switchIgModalTab;
window.copySafeCollectorSnippet = copySafeCollectorSnippet;
window.pasteFromClipboardToCollector = pasteFromClipboardToCollector;
window.submitCollectorJson = submitCollectorJson;

// ────────────────────────────────────────────────────────────────
// Chat History Sidebar (ChatGPT / Antigravity Style)
// ────────────────────────────────────────────────────────────────

function initSidebar() {
  const isExplicitlyOpen = localStorage.getItem("og_sidebar_collapsed") === "false";
  if (!isExplicitlyOpen && Dom.chatSidebar) {
    Dom.chatSidebar.classList.add("collapsed");
  }
}

function toggleSidebar(forceState) {
  if (!Dom.chatSidebar) return;
  if (typeof forceState === "boolean") {
    Dom.chatSidebar.classList.toggle("collapsed", !forceState);
  } else {
    Dom.chatSidebar.classList.toggle("collapsed");
  }
  const isCollapsed = Dom.chatSidebar.classList.contains("collapsed");
  localStorage.setItem("og_sidebar_collapsed", isCollapsed ? "true" : "false");
}

function startNewInvestigation() {
  window.location.href = "/chat";
}

async function loadConversationsList(filterQuery = "") {
  if (!Dom.sidebarChatList) return;
  try {
    const res = await fetch("/api/chat/conversations");
    if (!res.ok) return;
    const items = await res.json();
    State.rawConversations = items;

    renderSidebarItems(items, filterQuery);

    if (Dom.sidebarTotalCases) {
      Dom.sidebarTotalCases.textContent = `${items.length} Investigation${items.length === 1 ? '' : 's'}`;
    }
  } catch (err) {
    console.warn("Failed to load conversations:", err);
  }
}

function handleSidebarSearch(query) {
  renderSidebarItems(State.rawConversations || [], query);
}

function renderSidebarItems(items, query = "") {
  if (!Dom.sidebarChatList) return;
  Dom.sidebarChatList.innerHTML = "";

  const q = query.trim().toLowerCase();
  const filtered = q
    ? items.filter(c => (c.title || "").toLowerCase().includes(q) || (c.initial_message || "").toLowerCase().includes(q))
    : items;

  if (filtered.length === 0) {
    Dom.sidebarChatList.innerHTML = `<div class="sidebar-empty-state">${q ? "No matches found." : "No past investigations."}</div>`;
    return;
  }

  // Group by date: Today, Yesterday, Earlier
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const yesterday = new Date(today);
  yesterday.setDate(yesterday.getDate() - 1);

  const groups = { today: [], yesterday: [], earlier: [] };

  filtered.forEach(item => {
    const d = new Date(item.updated_at || item.created_at || Date.now());
    if (d >= today) {
      groups.today.push(item);
    } else if (d >= yesterday) {
      groups.yesterday.push(item);
    } else {
      groups.earlier.push(item);
    }
  });

  const renderGroup = (label, list) => {
    if (list.length === 0) return;
    const gLabel = document.createElement("div");
    gLabel.className = "sidebar-group-label";
    gLabel.textContent = label;
    Dom.sidebarChatList.appendChild(gLabel);

    list.forEach(c => {
      const itemEl = document.createElement("div");
      itemEl.className = "sidebar-chat-item" + (c.conversation_id === State.conversationId ? " active" : "");
      itemEl.id = `sidebar-item-${c.conversation_id}`;
      itemEl.onclick = () => selectConversation(c.conversation_id);

      const d = new Date(c.updated_at || c.created_at || Date.now());
      const timeStr = d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

      itemEl.innerHTML = `
        <div class="sidebar-item-header">
          <span class="sidebar-item-title" title="${escapeHtml(c.title)}">${escapeHtml(c.title)}</span>
          <span class="sidebar-item-date">${timeStr}</span>
        </div>
        <div class="sidebar-item-snippet">${escapeHtml(c.initial_message || "Investigation session")}</div>
        <div class="sidebar-item-actions">
          <button class="sidebar-btn-del" title="Delete conversation" onclick="deleteConversation('${c.conversation_id}', event)">[X]</button>
        </div>
      `;
      Dom.sidebarChatList.appendChild(itemEl);
    });
  };

  renderGroup("Today", groups.today);
  renderGroup("Yesterday", groups.yesterday);
  renderGroup("Earlier", groups.earlier);
}

async function selectConversation(convId) {
  if (!convId) return;
  State.conversationId = convId;

  // Update active class in sidebar
  document.querySelectorAll(".sidebar-chat-item").forEach(el => el.classList.remove("active"));
  const activeEl = document.getElementById(`sidebar-item-${convId}`);
  if (activeEl) activeEl.classList.add("active");

  try {
    window.history.replaceState(null, "", `/chat?c=${convId}`);
  } catch (_) {}

  // Clear existing messages
  if (Dom.stream) {
    Dom.stream.innerHTML = "";
    if (Dom.welcomeState) Dom.welcomeState.style.display = "none";
  }
  State.renderedCardKeys.clear();
  setStatus("loading", "LOADING CASE");

  try {
    // 1. Fetch historical messages
    const histRes = await fetch(`/api/chat/conversations/${convId}/history`);
    if (!histRes.ok) {
      if (histRes.status === 404) {
        // Conversation was deleted or doesn't exist — fallback to fresh welcome view
        console.warn(`Conversation ${convId} not found (404). Falling back to fresh state.`);
        State.conversationId = null;
        try {
          window.history.replaceState(null, "", "/chat");
        } catch (_) {}
        if (Dom.welcomeState) Dom.welcomeState.style.display = "";
        setStatus("ready", "READY");
        return;
      }
      throw new Error(`Server returned status ${histRes.status}`);
    }

    const histData = await histRes.json();
    const messages = histData.messages || [];
    if (messages.length === 0) {
      if (Dom.welcomeState) Dom.welcomeState.style.display = "";
    } else {
      messages.forEach(m => {
        appendMessage(m.role || "user", m.content || "");
      });
    }

    // 2. Fetch live state to rehydrate cards, map, activity, and graph
    const statusRes = await fetch(`/api/chat/conversations/${convId}/status`);
    if (statusRes.ok) {
      const stateData = await statusRes.json();
      await handleServerResponse(stateData);
    }
    setStatus("ready", "READY");
  } catch (err) {
    console.error("Failed to restore conversation:", err);
    State.conversationId = null;
    try {
      window.history.replaceState(null, "", "/chat");
    } catch (_) {}
    if (Dom.welcomeState) Dom.welcomeState.style.display = "";
    setStatus("ready", "READY");
  }
}

async function deleteConversation(convId, event) {
  if (event) event.stopPropagation();
  if (!confirm("Delete this investigation record?")) return;

  try {
    const res = await fetch(`/api/chat/conversations/${convId}`, { method: "DELETE" });
    if (res.ok) {
      if (State.conversationId === convId) {
        startNewInvestigation();
      } else {
        loadConversationsList();
      }
    }
  } catch (err) {
    alert("Failed to delete conversation: " + err.message);
  }
}

function clearAllDeletedConversations() {
  loadConversationsList();
}

// ────────────────────────────────────────────────────────────────
// Intel Hub Tab Switching
// ────────────────────────────────────────────────────────────────

function switchIntelTab(tabName) {
  State.activeIntelTab = tabName;

  // Toggle active button & slide indicator pill
  let activeBtn = null;
  document.querySelectorAll(".intel-tab-btn").forEach(btn => {
    const isMatch = btn.id === `tab-btn-${tabName}`;
    btn.classList.toggle("active", isMatch);
    if (isMatch) activeBtn = btn;
  });

  if (activeBtn) {
    const indicator = document.getElementById("intel-tab-indicator");
    if (indicator) {
      indicator.style.width = `${activeBtn.offsetWidth}px`;
      indicator.style.transform = `translateX(${activeBtn.offsetLeft}px)`;
    }
    try {
      activeBtn.scrollIntoView({ behavior: "smooth", block: "nearest", inline: "center" });
    } catch (_) {}
  }

  // Toggle active panel with smooth fade entrance
  document.querySelectorAll(".intel-tab-panel").forEach(panel => {
    const isActive = panel.id === `intel-panel-${tabName}`;
    panel.style.display = isActive ? "flex" : "none";
    panel.classList.toggle("active", isActive);
  });

  // If map tab selected, resize Leaflet map container
  if (tabName === "map" && State.mapInstance) {
    setTimeout(() => {
      State.mapInstance.invalidateSize();
    }, 120);
  }
}

// ────────────────────────────────────────────────────────────────
// Interactive Location Map (Leaflet.js)
// ────────────────────────────────────────────────────────────────

function renderLocationMap(markers, routes) {
  if (!window.L || !markers || markers.length === 0) return;
  const container = document.getElementById("intel-map-container");
  if (!container) return;

  // Initialize map if not existing
  if (!State.mapInstance) {
    State.mapInstance = L.map("intel-map-container", {
      zoomControl: true,
      attributionControl: false,
    }).setView([20.5937, 78.9629], 4); // Default India view

    // High-performance dark tiles (100% free, zero API key required, no watermark)
    L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}", {
      maxZoom: 16,
      attribution: "Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ",
    }).addTo(State.mapInstance);

    State.mapMarkersGroup = L.featureGroup().addTo(State.mapInstance);
    State.mapRoutesGroup = L.featureGroup().addTo(State.mapInstance);
  }

  // Clear existing markers and routes
  State.mapMarkersGroup.clearLayers();
  if (State.mapRoutesGroup) State.mapRoutesGroup.clearLayers();

  const countBadge = document.getElementById("intel-map-count");
  if (countBadge) countBadge.textContent = `${markers.length} PIN${markers.length === 1 ? '' : 'S'}`;

  markers.forEach(m => {
    if (typeof m.lat !== "number" || typeof m.lng !== "number") return;

    const customIcon = L.divIcon({
      className: "custom-osint-pin",
      iconSize: [16, 16],
      iconAnchor: [8, 8],
    });

    const marker = L.marker([m.lat, m.lng], { icon: customIcon });

    const imgThumb = m.image_url ? `<img src="${m.image_url}" style="width:100%;max-height:130px;object-fit:cover;border-radius:6px;margin-bottom:0.4rem;display:block;" referrerpolicy="no-referrer" />` : "";
    const popupHtml = `
      <div style="font-family:sans-serif;min-width:180px;max-width:240px;">
        ${imgThumb}
        <div style="font-weight:700;color:#38bdf8;font-size:0.85rem;">[GEO] ${escapeHtml(m.location_name)}</div>
        <div style="font-size:0.68rem;color:#94a3b8;font-family:monospace;margin-top:0.15rem;">[TIME] ${escapeHtml(m.timestamp || '')}</div>
        ${m.setting ? `<div style="font-size:0.73rem;color:#e2e8f0;margin-top:0.3rem;">${escapeHtml(m.setting)}</div>` : ''}
        ${m.post_url ? `<a href="${m.post_url}" target="_blank" rel="noopener noreferrer" style="color:#06b6d4;font-size:0.75rem;font-weight:600;display:inline-block;margin-top:0.4rem;">[IG] View Instagram Post</a>` : ''}
      </div>
    `;

    marker.bindPopup(popupHtml);
    State.mapMarkersGroup.addLayer(marker);
  });

  // Render Travel & Flight Routes
  const routesSummaryEl = document.getElementById("intel-flight-routes-summary");
  if (routes && routes.length > 0 && State.mapRoutesGroup) {
    let summaryTexts = [];
    routes.forEach(r => {
      if (r.origin_coords && r.destination_coords) {
        const poly = L.polyline([r.origin_coords, r.destination_coords], {
          color: "#38bdf8",
          weight: 2.5,
          opacity: 0.85,
          dashArray: "6, 8",
        });
        const tooltipContent = `[TRANSIT] <b>${escapeHtml(r.inferred_mode || 'Transit')}</b>: ${escapeHtml(r.origin_name)} -> ${escapeHtml(r.destination_name)} (~${r.distance_km} km | ${r.time_delta_hours}h gap)`;
        poly.bindTooltip(tooltipContent, { sticky: true });
        State.mapRoutesGroup.addLayer(poly);
        summaryTexts.push(`[TRANSIT] ${escapeHtml(r.origin_name)} -> ${escapeHtml(r.destination_name)} (${r.inferred_mode})`);
      }
    });
    if (routesSummaryEl) {
      routesSummaryEl.innerHTML = summaryTexts.join("<br/>");
    }
  } else if (routesSummaryEl) {
    routesSummaryEl.textContent = "";
  }

  // Fit bounds to include all markers
  try {
    const bounds = State.mapMarkersGroup.getBounds();
    if (bounds.isValid()) {
      State.mapInstance.fitBounds(bounds.pad(0.3));
    }
  } catch (_) {}
}

// ────────────────────────────────────────────────────────────────
// Activity Cadence & Sleep Inference Analytics (Chart.js)
// ────────────────────────────────────────────────────────────────

function renderActivityAnalytics(actData) {
  if (!window.Chart || !actData) return;

  // Update summary metrics
  const pEl = document.getElementById("act-metric-peak");
  const dEl = document.getElementById("act-metric-dormant");
  const dayEl = document.getElementById("act-metric-day");
  const tzEl = document.getElementById("act-metric-tz");

  if (pEl && actData.inferred_peak_window) pEl.textContent = actData.inferred_peak_window;
  if (dEl && actData.inferred_dormant_window) dEl.textContent = actData.inferred_dormant_window;
  if (dayEl && actData.most_active_day) dayEl.textContent = actData.most_active_day;
  if (tzEl && actData.inferred_timezone) tzEl.textContent = actData.inferred_timezone;

  const canvas = document.getElementById("activity-chart-canvas");
  if (!canvas) return;

  if (State.activityChartInstance) {
    State.activityChartInstance.destroy();
  }

  const hoursLabels = Array.from({ length: 24 }, (_, i) => `${i}h`);
  const hoursData = actData.hours_distribution || Array(24).fill(0);

  const ctx = canvas.getContext("2d");
  State.activityChartInstance = new Chart(ctx, {
    type: "bar",
    data: {
      labels: hoursLabels,
      datasets: [{
        label: "Posts Density",
        data: hoursData,
        backgroundColor: "rgba(6, 182, 212, 0.45)",
        borderColor: "#06b6d4",
        borderWidth: 1.5,
        borderRadius: 4,
        hoverBackgroundColor: "#38bdf8",
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            title: (items) => `Hour: ${items[0].label} UTC`,
            label: (item) => `Posts detected: ${item.raw}`,
          },
        },
      },
      scales: {
        x: {
          grid: { display: false },
          ticks: { color: "#64748b", font: { size: 9, family: "monospace" } },
        },
        y: {
          beginAtZero: true,
          grid: { color: "rgba(255, 255, 255, 0.05)" },
          ticks: { stepSize: 1, color: "#64748b", font: { size: 9, family: "monospace" } },
        },
      },
    },
  });
}

// ────────────────────────────────────────────────────────────────
// Interactive Social Network Graph (D3.js Force Simulation)
// ────────────────────────────────────────────────────────────────

function renderNetworkGraph(graphData) {
  if (!window.d3 || !graphData || !graphData.nodes || graphData.nodes.length === 0) return;
  const svg = d3.select("#network-graph-svg");
  if (svg.empty()) return;

  svg.selectAll("*").remove();

  const container = document.getElementById("intel-network-container");
  const width = container ? container.clientWidth : 360;
  const height = container ? container.clientHeight : 380;

  const colorMap = {
    target: "#f59e0b",         // Gold/Amber
    collaborator: "#06b6d4",   // Cyan
    co_tagged: "#10b981",      // Emerald
    peer_commented: "#ec4899", // Pink
    commenter: "#8b5cf6",      // Purple
    companion: "#38bdf8",      // Sky Blue
  };

  const simulation = d3.forceSimulation(graphData.nodes)
    .force("link", d3.forceLink(graphData.links).id(d => d.id).distance(80))
    .force("charge", d3.forceManyBody().strength(-200))
    .force("center", d3.forceCenter(width / 2, height / 2))
    .force("collision", d3.forceCollide().radius(26));

  const g = svg.append("g");

  // Zoom & Pan
  svg.call(d3.zoom().scaleExtent([0.4, 3]).on("zoom", (event) => {
    g.attr("transform", event.transform);
  }));

  // Links
  const link = g.append("g")
    .attr("class", "links")
    .selectAll("line")
    .data(graphData.links)
    .enter().append("line")
    .attr("class", "network-link")
    .attr("stroke-width", d => Math.sqrt(d.weight || 1) * 1.5);

  // Nodes
  const node = g.append("g")
    .attr("class", "nodes")
    .selectAll("g")
    .data(graphData.nodes)
    .enter().append("g")
    .call(d3.drag()
      .on("start", (event, d) => {
        if (!event.active) simulation.alphaTarget(0.3).restart();
        d.fx = d.x;
        d.fy = d.y;
      })
      .on("drag", (event, d) => {
        d.fx = event.x;
        d.fy = event.y;
      })
      .on("end", (event, d) => {
        if (!event.active) simulation.alphaTarget(0);
        d.fx = null;
        d.fy = null;
      }));

  node.append("circle")
    .attr("r", d => d.group === "target" ? 18 : 12)
    .attr("fill", d => colorMap[d.group] || "#64748b")
    .attr("class", "network-node");

  node.append("text")
    .text(d => d.label)
    .attr("x", 14)
    .attr("y", 4)
    .attr("class", "network-label");

  // Tooltip
  const tooltip = document.getElementById("network-node-tooltip");
  node.on("mouseover", (event, d) => {
    if (!tooltip) return;
    tooltip.style.display = "block";
    tooltip.innerHTML = `<strong>${escapeHtml(d.label)}</strong><br/><span style="color:#94a3b8">${escapeHtml(d.role || '')}</span>`;
  }).on("mousemove", (event) => {
    if (!tooltip) return;
    const rect = container.getBoundingClientRect();
    tooltip.style.left = (event.clientX - rect.left + 12) + "px";
    tooltip.style.top = (event.clientY - rect.top + 12) + "px";
  }).on("mouseout", () => {
    if (tooltip) tooltip.style.display = "none";
  });

  simulation.on("tick", () => {
    link
      .attr("x1", d => d.source.x)
      .attr("y1", d => d.source.y)
      .attr("x2", d => d.target.x)
      .attr("y2", d => d.target.y);

    node
      .attr("transform", d => `translate(${d.x},${d.y})`);
  });
}

// ────────────────────────────────────────────────────────────────
// Publication-Grade Dossier Export & Print Preview
// ────────────────────────────────────────────────────────────────

async function exportDossier(format = "html") {
  if (!State.conversationId) {
    alert("Please initiate an investigation before exporting.");
    return;
  }
  try {
    const res = await postJson(`/api/chat/conversations/${State.conversationId}/export`, { format: format });
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    const content = data.content;

    if (format === "html") {
      const blob = new Blob([content], { type: "text/html;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `OSINT_Dossier_Case_${State.conversationId.slice(0, 8)}.html`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } else if (format === "json") {
      const blob = new Blob([content], { type: "application/json;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `OSINT_Telemetry_Case_${State.conversationId.slice(0, 8)}.json`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } else {
      // Markdown download
      const blob = new Blob([content], { type: "text/markdown;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `OSINT_Dossier_Case_${State.conversationId.slice(0, 8)}.md`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    }
  } catch (err) {
    alert("Failed to export dossier: " + err.message);
  }
}

async function openPrintPreview() {
  if (!State.conversationId) {
    alert("Please initiate an investigation before printing.");
    return;
  }
  try {
    const res = await postJson(`/api/chat/conversations/${State.conversationId}/export`, { format: "html" });
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    const w = window.open("", "_blank");
    if (w) {
      w.document.open();
      w.document.write(data.content);
      w.document.close();
    }
  } catch (err) {
    alert("Failed to open print preview: " + err.message);
  }
}

function renderNarrativeStory(narrativeData) {
  if (!narrativeData) return;
  const summaryEl = document.getElementById("intel-story-summary");
  const listEl = document.getElementById("story-chapters-list");
  if (!listEl) return;

  if (summaryEl && narrativeData.summary) {
    summaryEl.textContent = narrativeData.summary;
  }

  const chapters = narrativeData.chapters || [];
  if (chapters.length === 0) return;

  listEl.innerHTML = "";
  chapters.forEach(ch => {
    const card = document.createElement("div");
    card.className = "story-chapter-card";

    const thumbImg = ch.image_url ? `<img src="${ch.image_url}" style="width:100%;max-height:140px;object-fit:cover;border-radius:4px;margin-bottom:0.4rem;display:block;" referrerpolicy="no-referrer" />` : "";
    const postLink = ch.post_url ? `<a href="${ch.post_url}" target="_blank" rel="noopener noreferrer" style="color:#38bdf8;font-size:0.72rem;font-weight:600;">[INSPECT] View Post</a>` : "";

    card.innerHTML = `
      <div class="story-ch-top">
        <span class="story-ch-badge">CHAPTER ${escapeHtml(String(ch.chapter || '•'))}</span>
        <span class="story-ch-meta">[TIME] ${escapeHtml(ch.timestamp || '')}</span>
      </div>
      <div class="story-ch-title">${escapeHtml(ch.title || '')}</div>
      ${thumbImg}
      <div class="story-ch-content">${escapeHtml(ch.content || '')}</div>
      <div class="story-ch-footer">
        <span style="color:#94a3b8;font-family:var(--font-mono);font-size:0.7rem;">[GEO] ${escapeHtml(ch.location || '')}</span>
        ${postLink}
      </div>
    `;
    listEl.appendChild(card);
  });
}

function renderPlatformPivot(pivotData) {
  if (!pivotData) return;
  const grid = document.getElementById("intel-pivot-grid");
  const badge = document.getElementById("intel-pivot-badge");
  if (!grid) return;

  const matches = pivotData.matches || [];
  const foundCount = pivotData.found_count || 0;
  if (badge) badge.textContent = `${foundCount} FOUND`;

  if (matches.length === 0) return;

  grid.innerHTML = "";
  matches.forEach(m => {
    const isFound = m.status === "FOUND";
    const card = document.createElement(isFound ? "a" : "div");
    card.className = `pivot-card ${isFound ? 'found' : 'not-found'}`;
    if (isFound && m.url) {
      card.href = m.url;
      card.target = "_blank";
      card.rel = "noopener noreferrer";
    }

    card.innerHTML = `
      <div class="pivot-card-top">
        <div class="pivot-card-identity">
          <span class="pivot-icon">[PIVOT]</span>
          <span class="pivot-name">${escapeHtml(m.platform || '')}</span>
        </div>
        <span class="pivot-badge ${isFound ? 'verified' : 'none'}">${isFound ? 'FOUND' : 'NOT FOUND'}</span>
      </div>
      ${m.snippet ? `<div class="pivot-snippet">${escapeHtml(m.snippet)}</div>` : ''}
    `;
    grid.appendChild(card);
  });
}

async function triggerCrossCorrelation() {
  const inputEl = document.getElementById("correlate-target-input");
  const resBox = document.getElementById("correlate-result-box");
  if (!inputEl || !resBox) return;

  const companion = String(inputEl ? inputEl.value : "").trim().replace(/^@/, "");
  if (!companion) {
    alert("Please enter a companion handle to compare (e.g. harsh_mishra_187).");
    return;
  }

  const currentTarget = State.currentTargetValue ? String(State.currentTargetValue).replace(/^@/, "") : "";
  if (!currentTarget) {
    alert("Please select or specify a primary target first.");
    return;
  }

  resBox.style.display = "block";
  resBox.innerHTML = `Analyzing cross-correlation between <b>@${escapeHtml(currentTarget)}</b> and <b>@${escapeHtml(companion)}</b>...`;

  try {
    const res = await postJson("/api/chat/correlate", {
      target_a: currentTarget,
      target_b: companion
    });
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();

    const mutuals = (data.mutual_companions || []).map(m => `@${m}`).join(", ") || "None identified";
    const locs = (data.mutual_locations || []).join(", ") || "None shared";

    resBox.innerHTML = `
      <div style="font-weight:700;color:#38bdf8;margin-bottom:0.25rem;">
        [CORRELATION SCORE]: <span style="color:#22c55e;">${data.correlation_score}% (${data.confidence})</span>
      </div>
      <div style="font-size:0.72rem;color:var(--text-color);margin-bottom:0.25rem;">
        <b>Verdict:</b> ${escapeHtml(data.verdict || '')}
      </div>
      <div style="font-size:0.7rem;color:var(--text-muted);font-family:var(--font-mono);">
        <b>[MUTUAL ASSOCIATES]:</b> ${escapeHtml(mutuals)}<br/>
        <b>[COMMON GEOTAGS]:</b> ${escapeHtml(locs)}
      </div>
    `;
  } catch (err) {
    resBox.innerHTML = `<span style="color:#ef4444;">Correlation query failed: ${escapeHtml(err.message)}</span>`;
  }
}

// Global window bindings
window.quickFillAndSend = quickFillAndSend;
window.appendRecoveryTelemetryCard = appendRecoveryTelemetryCard;
window.renderRecoveryTelemetryIntel = renderRecoveryTelemetryIntel;
window.toggleSidebar = toggleSidebar;
window.startNewInvestigation = startNewInvestigation;
window.selectConversation = selectConversation;
window.deleteConversation = deleteConversation;
window.handleSidebarSearch = handleSidebarSearch;
window.clearAllDeletedConversations = clearAllDeletedConversations;
window.switchIntelTab = switchIntelTab;
window.exportDossier = exportDossier;
window.exportReport = exportDossier;
window.openPrintPreview = openPrintPreview;
window.renderLocationMap = renderLocationMap;
window.renderActivityAnalytics = renderActivityAnalytics;
window.renderNetworkGraph = renderNetworkGraph;
window.renderNarrativeStory = renderNarrativeStory;
window.renderPlatformPivot = renderPlatformPivot;
window.triggerCrossCorrelation = triggerCrossCorrelation;

function quickFillAndSend(text) {
  if (!text) return;
  if (Dom.input) {
    Dom.input.value = text;
  }
  if (State.conversationId) {
    appendUserMessage(text);
    continueConversation(text);
  } else {
    appendUserMessage(text);
    startConversation(text);
  }
}

function appendRecoveryTelemetryCard(data) {
  if (!data) return;
  const row = document.createElement("div");
  row.className = "message-row ai";

  const avatar = document.createElement("div");
  avatar.className = "message-avatar ai-avatar";
  avatar.textContent = "AR";

  const card = document.createElement("div");
  card.className = "recovery-intelligence-card";

  const uname = data.username || "target";
  const fullName = data.full_name || uname;
  const pk = data.pk || "Unavailable";
  const recoveryStatus = data.recovery_status || "unknown";
  const isDirect = recoveryStatus === "direct_dispatched" && (data.masked_email || data.masked_phone);
  const isCheckpoint = recoveryStatus === "checkpoint_required";
  const resetUrl = data.direct_reset_url || `https://www.instagram.com/accounts/password/reset/?username=${encodeURIComponent(uname)}`;

  const candidates = data.unmasked_candidates || [];

  let statusPill = isDirect
    ? `<span class="recovery-status-pill" style="color:#10b981; border-color:rgba(16,185,129,0.4); background:rgba(16,185,129,0.15)">COORDINATES DECODED</span>`
    : `<span class="recovery-status-pill" style="color:#f59e0b; border-color:rgba(245,158,11,0.4); background:rgba(245,158,11,0.15)">reCAPTCHA CHECKPOINT</span>`;

  let coordsSection = "";
  if (isDirect) {
    coordsSection = `
      <div class="recovery-coords-grid">
        ${data.masked_email ? `
        <div class="recovery-coord-box email-box">
          <div class="recovery-coord-label">[TELEMETRY] OBFUSCATED EMAIL HINT</div>
          <div class="recovery-coord-value">${escapeHtml(data.masked_email)}</div>
          <div class="recovery-coord-sub">Extracted directly from Instagram</div>
        </div>` : ''}
        ${data.masked_phone ? `
        <div class="recovery-coord-box phone-box">
          <div class="recovery-coord-label">[TELEMETRY] OBFUSCATED PHONE HINT</div>
          <div class="recovery-coord-value">${escapeHtml(data.masked_phone)}</div>
          <div class="recovery-coord-sub">Extracted directly from Instagram</div>
        </div>` : ''}
      </div>
    `;
  } else {
    coordsSection = `
      <div style="background:rgba(245,158,11,0.06); border:1px solid rgba(245,158,11,0.3); border-radius:6px; padding:0.75rem; margin-bottom:0.85rem; font-size:0.78rem;">
        <div style="font-weight:700; color:#fbbf24; margin-bottom:0.35rem; display:flex; align-items:center; gap:0.4rem;">
          <span>[GUARD]</span> <span>Meta Edge Protection: Google reCAPTCHA Enterprise Active</span>
        </div>
        <p style="color:var(--text-color); margin:0 0 0.5rem 0; line-height:1.4;">
          Meta's anti-scraping shield serves an interactive reCAPTCHA before dispatching contact masks to automated scripts.
        </p>
        <div style="display:flex; flex-wrap:wrap; gap:0.4rem;">
          <a href="${escapeHtml(resetUrl)}" target="_blank" rel="noopener noreferrer" class="btn-recovery-pivot" style="display:inline-flex; align-items:center; gap:0.35rem; text-decoration:none; background:#0ea5e9; color:#fff;">
            <span>[PORTAL]</span> Open Official Instagram Password Reset
          </a>
        </div>
        <div style="margin-top:0.5rem; font-size:0.72rem; color:var(--text-muted); font-family:var(--font-mono);">
          <strong>[NOTE]:</strong> If you see the masked email (e.g. <code>n*******7@gmail.com</code>) on Instagram, paste it as <code>mask: n*******7@gmail.com</code> to instantly unmask and verify!
        </div>
      </div>
    `;
  }

  let candidatesHtml = "";
  if (candidates.length > 0) {
    const listHtml = candidates.map((c, idx) => {
      const isTop = idx === 0;
      const isVerified = (c.confidence >= 98) || (data.confirmed_active_email && data.confirmed_active_email.email.toLowerCase() === c.email.toLowerCase());
      const barColor = isVerified ? "#10b981" : (isTop ? "#10b981" : "#0ea5e9");
      const badgeText = isVerified ? "[CONFIRMED REAL EMAIL]" : `${c.confidence}% Match ${isTop ? '[TOP]' : ''}`;
      return `
        <div class="recovery-candidate-item ${isVerified ? 'top-match verified-active-lead' : (isTop ? 'top-match' : '')}" style="${isVerified ? 'border: 1.5px solid #10b981; background: rgba(16,185,129,0.08);' : ''}">
          <div class="recovery-cand-header">
            <span class="recovery-cand-email">[TARGET] <strong>${escapeHtml(c.email)}</strong></span>
            <span class="recovery-cand-score" style="color:${barColor}; font-weight:700;">${badgeText}</span>
          </div>
          <div class="recovery-cand-meter">
            <div class="recovery-meter-fill" style="width:${c.confidence}%; background:${barColor};"></div>
          </div>
          <div class="recovery-cand-rationale">${escapeHtml(c.rationale)}</div>
          ${isVerified ? `
          <div style="margin-top:0.35rem; font-size:0.75rem; color:#10b981; font-weight:600; display:flex; align-items:center; gap:0.35rem;">
            <span>[CONFIRMED]</span> Live registrations detected via automated Holehe chaining!
          </div>` : `
          <button class="btn-recovery-pivot" onclick="quickFillAndSend('${escapeHtml(c.holehe_action || 'verify email ' + c.email)}')">[RUN] Verify via Holehe</button>
          `}
        </div>
      `;
    }).join("");

    const titleText = data.confirmed_active_email ? "[IDENTIFIED EMAIL] Verified Real Email Discovered (Holehe Chained):" : (isDirect ? "[TARGET] Heuristic Algorithmic Unmasked Candidates:" : "[TARGET] Target Identity-Derived Permutation Leads:");
    candidatesHtml = `
      <div class="recovery-candidates-section">
        <div style="font-size:0.75rem; color:#38bdf8; font-weight:700; margin-bottom:0.5rem; text-transform:uppercase; letter-spacing:0.5px;">${titleText}</div>
        <div class="recovery-candidates-list">${listHtml}</div>
      </div>
    `;
  }

  card.innerHTML = `
    <div class="recovery-card-header">
      <div class="recovery-header-left">
        <span class="recovery-header-badge">[AUTH RECOVERY FORENSICS]</span>
        <h3 class="recovery-title">@${escapeHtml(uname)} <span style="font-size:0.85rem; font-weight:normal; opacity:0.8">(${escapeHtml(fullName)})</span></h3>
        <div style="font-size:0.7rem; color:var(--text-muted); font-family:var(--font-mono); margin-top:0.2rem;">Verified Instagram PK: <strong>${escapeHtml(pk)}</strong></div>
      </div>
      ${statusPill}
    </div>

    ${coordsSection}
    ${candidatesHtml}
  `;

  row.appendChild(avatar);
  row.appendChild(card);
  Dom.stream.appendChild(row);
  scrollBottom();
}

function renderRecoveryTelemetryIntel(data) {
  if (!data) return;
  const card = document.getElementById("hub-recovery-card");
  const content = document.getElementById("hub-recovery-content");
  if (!card || !content) return;

  const uname = data.username || "target";
  const pk = data.pk || "Unavailable";
  const recoveryStatus = data.recovery_status || "unknown";
  const isDirect = recoveryStatus === "direct_dispatched" && (data.masked_email || data.masked_phone);
  const resetUrl = data.direct_reset_url || `https://www.instagram.com/accounts/password/reset/?username=${encodeURIComponent(uname)}`;
  const topCandidate = data.top_candidate || (data.unmasked_candidates && data.unmasked_candidates[0]);

  let topHtml = "";
  if (topCandidate) {
    topHtml = `
      <div style="background:rgba(16, 185, 129, 0.08); border:1px solid rgba(16, 185, 129, 0.3); border-radius:4px; padding:0.45rem 0.6rem; margin-top:0.4rem;">
        <div style="display:flex; justify-content:space-between; font-size:0.75rem; font-weight:700;">
          <span style="color:#10b981;">[LEAD] Top Candidate Lead:</span>
          <span style="color:#10b981;">${topCandidate.confidence}% Match</span>
        </div>
        <div style="font-size:0.82rem; font-weight:700; color:#f8fafc; margin-top:0.25rem;">${escapeHtml(topCandidate.email)}</div>
        <button class="btn-dossier-action" style="margin-top:0.35rem; width:100%; padding:0.35rem 0.5rem; font-size:0.72rem; background:#10b981; color:#0f172a; border:none; border-radius:4px; cursor:pointer; font-weight:700;" onclick="quickFillAndSend('${escapeHtml(topCandidate.holehe_action || 'verify email ' + topCandidate.email)}')">[RUN] VERIFY VIA HOLEHE</button>
      </div>
    `;
  }

  let coordsHtml = "";
  if (isDirect) {
    coordsHtml = `
      <div style="display:flex; flex-direction:column; gap:0.4rem;">
        ${data.masked_email ? `
        <div style="display:flex; justify-content:space-between; align-items:center; background:rgba(255,255,255,0.03); padding:0.35rem 0.5rem; border-radius:4px; border:1px solid rgba(255,255,255,0.08);">
          <span style="color:var(--text-muted); font-size:0.72rem;">Masked Email:</span>
          <code style="color:#38bdf8; font-weight:700; font-size:0.78rem;">${escapeHtml(data.masked_email)}</code>
        </div>` : ''}
        ${data.masked_phone ? `
        <div style="display:flex; justify-content:space-between; align-items:center; background:rgba(255,255,255,0.03); padding:0.35rem 0.5rem; border-radius:4px; border:1px solid rgba(255,255,255,0.08);">
          <span style="color:var(--text-muted); font-size:0.72rem;">Masked Phone:</span>
          <code style="color:#38bdf8; font-weight:700; font-size:0.78rem;">${escapeHtml(data.masked_phone)}</code>
        </div>` : ''}
      </div>
    `;
  } else {
    coordsHtml = `
      <div style="font-size:0.72rem; color:#fbbf24; background:rgba(245,158,11,0.08); padding:0.4rem 0.5rem; border-radius:4px; border:1px solid rgba(245,158,11,0.3); margin-bottom:0.35rem;">
        [GUARD] Meta reCAPTCHA Active on Reset Gateway.
        <a href="${escapeHtml(resetUrl)}" target="_blank" rel="noopener noreferrer" style="color:#38bdf8; display:block; margin-top:0.25rem; font-weight:700; text-decoration:none;">[PORTAL] Open Reset Page ↗</a>
      </div>
      <div style="font-size:0.7rem; color:var(--text-muted); font-family:var(--font-mono);">
        Real Target PK: <strong style="color:#f8fafc;">${escapeHtml(pk)}</strong>
      </div>
    `;
  }

  content.innerHTML = `
    ${coordsHtml}
    ${topHtml}
  `;

  card.style.display = "block";
}

function appendHandleMutationCard(data) {
  if (!data) return;
  const row = document.createElement("div");
  row.className = "message-row ai";

  const avatar = document.createElement("div");
  avatar.className = "message-avatar ai-avatar";
  avatar.textContent = "AR";

  const card = document.createElement("div");
  card.className = "handle-mutation-card";

  const rootHandle = data.root_handle || "target";
  const fullName = data.full_name || "";
  const matches = data.discovered_matches || [];
  const allMutations = data.mutations_evaluated || [];

  let matchesHtml = "";
  if (matches.length > 0) {
    const listHtml = matches.map(m => `
      <div class="mutation-match-item">
        <div class="mutation-match-left">
          <span class="mutation-plat-icon">[NODE]</span>
          <div class="mutation-plat-info">
            <span class="mutation-plat-name">${escapeHtml(m.platform)}</span>
            <code class="mutation-handle-tag">@${escapeHtml(m.handle)}</code>
          </div>
        </div>
        <div class="mutation-match-meta">
          <span class="mutation-strategy-pill">${escapeHtml(m.mutation_strategy || 'Pattern Match')}</span>
          <a href="${escapeHtml(m.url)}" target="_blank" rel="noopener noreferrer" class="btn-mutation-open">Open Profile ↗</a>
        </div>
      </div>
    `).join("");

    matchesHtml = `
      <div class="mutation-matches-section">
        <div class="mutation-section-title">[DISCOVERED ALTERNATE PLATFORMS] (${matches.length})</div>
        <div class="mutation-matches-list">${listHtml}</div>
      </div>
    `;
  } else {
    matchesHtml = `
      <div class="mutation-empty-box">
        No immediate public profiles discovered on standard major registries. Target may use private or customized alias structures.
      </div>
    `;
  }

  let candidatesPills = allMutations.slice(0, 10).map(c => `
    <span class="mutation-cand-pill" title="${escapeHtml(c.strategy)}">
      <code>@${escapeHtml(c.handle)}</code>
      <span class="mutation-cand-score">${c.confidence}%</span>
    </span>
  `).join("");

  card.innerHTML = `
    <div class="mutation-card-header">
      <div class="mutation-header-left">
        <span class="mutation-header-badge">[TACTICAL HANDLE MUTATION ENGINE]</span>
        <h3 class="mutation-title">@${escapeHtml(rootHandle)} ${fullName ? `<span style="font-size:0.85rem; font-weight:normal; opacity:0.8">(${escapeHtml(fullName)})</span>` : ''}</h3>
        <div class="mutation-subtext">Swept ${allMutations.length} psychological variants across 10+ social registries</div>
      </div>
      <span class="mutation-count-pill">${matches.length} MATCHES</span>
    </div>

    ${matchesHtml}

    <div class="mutation-patterns-drawer">
      <div class="mutation-patterns-title">[VARIANTS] Synthesized Pattern Variants:</div>
      <div class="mutation-pills-wrap">${candidatesPills}</div>
    </div>
  `;

  row.appendChild(avatar);
  row.appendChild(card);
  Dom.stream.appendChild(row);
  scrollBottom();
}

function appendFacialBiometricCard(data) {
  if (!data) return;
  const row = document.createElement("div");
  row.className = "message-row ai";

  const avatar = document.createElement("div");
  avatar.className = "message-avatar ai-avatar";
  avatar.textContent = "AR";

  const card = document.createElement("div");
  card.className = "facial-biometric-card";

  const target = data.target_username || "target";
  const label = data.candidate_label || "Candidate Profile";
  const score = Math.max(0, Math.min(100, Number(data.match_confidence || 0)));
  const classification = data.classification || "UNKNOWN";
  const badgeEmoji = data.badge_emoji || "[USER]";
  const badgeText = data.badge_text || classification;
  const summary = data.forensic_summary || "";
  const markers = data.anatomical_markers || [];
  const differences = data.key_differences || [];

  const refThumb = data.reference_thumbnail || "";
  const candThumb = data.candidate_thumbnail || "";

  const isVerified = score >= 85;
  const scoreColor = isVerified ? "#10b981" : (score >= 65 ? "#38bdf8" : "#f59e0b");
  const ringCircumference = 2 * Math.PI * 38;
  const targetOffset = ringCircumference * (1 - score / 100);

  let markersHtml = markers.map(m => `
    <li class="biometric-marker-item marker-match">
      <span class="marker-icon">[OK]</span>
      <span class="marker-text">${escapeHtml(m)}</span>
    </li>
  `).join("");

  let diffsHtml = differences.map(d => `
    <li class="biometric-marker-item marker-diff">
      <span class="marker-icon">!</span>
      <span class="marker-text">${escapeHtml(d)}</span>
    </li>
  `).join("");

  card.innerHTML = `
    <div class="biometric-card-header">
      <div class="biometric-header-left">
        <span class="biometric-header-badge">FACIAL BIOMETRIC VERIFICATION</span>
        <h3 class="biometric-title">@${escapeHtml(target)} <span style="font-size:0.85rem; font-weight:normal; opacity:0.7">vs</span> ${escapeHtml(label)}</h3>
      </div>
      <span class="biometric-status-pill" style="border-color:${scoreColor}; color:${scoreColor}; background:var(--bg-elevated);">
        ${badgeEmoji} ${escapeHtml(badgeText)}
      </span>
    </div>

    <div class="biometric-compare-row">
      <div class="biometric-avatar-col">
        <div class="biometric-thumb-frame">
          <img src="${refThumb}" alt="Reference Avatar" class="biometric-thumb-img" />
          <div class="biometric-thumb-tag">REFERENCE AVATAR</div>
        </div>
      </div>

      <div class="biometric-gauge-col">
        <div class="biometric-ring-wrap">
          <svg class="biometric-ring-svg" viewBox="0 0 88 88" aria-hidden="true">
            <circle class="biometric-ring-bg" cx="44" cy="44" r="38"></circle>
            <circle class="biometric-ring-progress" cx="44" cy="44" r="38"
              stroke="${scoreColor}"
              stroke-dasharray="${ringCircumference.toFixed(2)}"
              stroke-dashoffset="${ringCircumference.toFixed(2)}"></circle>
          </svg>
          <div class="biometric-ring-center">
            <div class="biometric-score-num" style="color:${scoreColor};">${score}%</div>
            <div class="biometric-score-label">MATCH</div>
          </div>
        </div>
        <div class="biometric-confidence-bar">
          <div class="biometric-confidence-fill" style="width:0%; background:${scoreColor}; transition:width 820ms var(--ease-out);"></div>
        </div>
      </div>

      <div class="biometric-avatar-col">
        <div class="biometric-thumb-frame">
          <img src="${candThumb}" alt="Candidate Avatar" class="biometric-thumb-img" />
          <div class="biometric-thumb-tag">CANDIDATE AVATAR</div>
        </div>
      </div>
    </div>

    <div class="biometric-summary-box">
      <div class="biometric-summary-title">Forensic Biometric Evaluation</div>
      <p class="biometric-summary-text">${escapeHtml(summary)}</p>
    </div>

    ${markers.length > 0 ? `
    <div class="biometric-markers-box">
      <div class="biometric-markers-title">Anatomical Biometric Consistency</div>
      <ul class="biometric-markers-list">${markersHtml}</ul>
    </div>` : ''}

    ${differences.length > 0 ? `
    <div class="biometric-markers-box" style="margin-top:0.4rem;">
      <div class="biometric-markers-title" style="color:var(--amber);">Differentiating Artifacts</div>
      <ul class="biometric-markers-list">${diffsHtml}</ul>
    </div>` : ''}
  `;

  row.appendChild(avatar);
  row.appendChild(card);
  Dom.stream.appendChild(row);
  scrollBottom();

  requestAnimationFrame(() => {
    requestAnimationFrame(() => {
      const ringEl = card.querySelector(".biometric-ring-progress");
      const fillEl = card.querySelector(".biometric-confidence-fill");
      if (ringEl) ringEl.style.strokeDashoffset = targetOffset.toFixed(2);
      if (fillEl) fillEl.style.width = `${score}%`;
    });
  });
}


// ── Live Instagram Account Health & Anti-Ban Cooldown Timer ───────────────────
let _igHealthState = null;
let _igCooldownRemaining = 0;
let _igCooldownTimerId = null;

function _formatMmSs(sec) {
  const s = Math.max(0, Math.floor(sec));
  const m = String(Math.floor(s / 60)).padStart(2, "0");
  const r = String(s % 60).padStart(2, "0");
  return `${m}:${r}`;
}

function renderIgHealthPill(data) {
  if (!data) return;
  _igHealthState = data;
  _igCooldownRemaining = Number(data.cooldown_remaining_seconds || 0);

  const pill = document.getElementById("ig-health-pill");
  const dot = document.getElementById("ig-health-dot");
  const lbl = document.getElementById("ig-health-label");
  const modalBadge = document.getElementById("ig-modal-health-badge");
  const scanBtn = document.getElementById("ig-auto-scan-btn");

  const remStr = _igCooldownRemaining > 0 ? _formatMmSs(_igCooldownRemaining) : "";
  const quota = `${data.scans_remaining ?? 6}/${data.scans_limit ?? 6}`;

  let text = `IG SAFE (${quota})`;
  let icon = "[SHIELD]";
  let color = "#10b981";
  let bg = "rgba(16,185,129,0.12)";
  let border = "rgba(16,185,129,0.35)";

  if (data.status === "CIRCUIT_OPEN") {
    icon = "[BLOCKED]";
    text = `LOCKED ${remStr}`;
    color = "#ef4444";
    bg = "rgba(239,68,68,0.14)";
    border = "rgba(239,68,68,0.45)";
  } else if (data.status === "COOLDOWN" && _igCooldownRemaining > 0) {
    icon = "⏳";
    text = `COOLDOWN ${remStr}`;
    color = "#f59e0b";
    bg = "rgba(245,158,11,0.14)";
    border = "rgba(245,158,11,0.45)";
  } else if (data.active_scan_target) {
    icon = "[ACTIVE]";
    text = `SCANNING @${data.active_scan_target}`;
    color = "#38bdf8";
    bg = "rgba(56,189,248,0.14)";
    border = "rgba(56,189,248,0.45)";
  }

  if (pill && dot && lbl) {
    dot.textContent = icon;
    lbl.textContent = text;
    pill.style.color = color;
    pill.style.background = bg;
    pill.style.borderColor = border;
    pill.title = data.reason || "Instagram Account Health & Cooldown Guard";
  }
  if (modalBadge) {
    modalBadge.textContent = `${icon} ${text}`;
    modalBadge.style.color = color;
  }
  if (scanBtn) {
    scanBtn.disabled = !data.safe_to_scan;
    scanBtn.style.opacity = data.safe_to_scan ? "1" : "0.55";
  }
}

async function refreshIgHealthPill() {
  try {
    const resp = await fetch("/api/chat/ig/health");
    if (!resp.ok) return;
    const data = await resp.json();
    renderIgHealthPill(data);
  } catch (_) {}
}

function startIgHealthPolling() {
  refreshIgHealthPill();
  if (_igCooldownTimerId) clearInterval(_igCooldownTimerId);
  _igCooldownTimerId = setInterval(() => {
    if (_igCooldownRemaining > 0) {
      _igCooldownRemaining -= 1;
      if (_igHealthState) {
        _igHealthState.cooldown_remaining_seconds = _igCooldownRemaining;
        if (_igCooldownRemaining <= 0) {
          refreshIgHealthPill();
        } else {
          renderIgHealthPill(_igHealthState);
        }
      }
    }
  }, 1000);
  setInterval(refreshIgHealthPill, 15000);
}

async function runAutoStealthIgScan() {
  const input = document.getElementById("ig-auto-target-input");
  const statusEl = document.getElementById("ig-auto-scan-status");
  const btn = document.getElementById("ig-auto-scan-btn");
  const target = (input?.value || "").trim().replace(/^@/, "");

  if (!target) {
    if (statusEl) {
      statusEl.style.display = "block";
      statusEl.style.color = "#f59e0b";
      statusEl.textContent = "Please enter a target Instagram username.";
    }
    return;
  }

  if (btn) {
    btn.disabled = true;
    btn.textContent = "⏳ Scanning...";
  }
  if (statusEl) {
    statusEl.style.display = "block";
    statusEl.style.color = "#38bdf8";
    statusEl.textContent = `Launching headless Chromium stealth collector for @${target} (15–35s)...`;
  }

  try {
    const resp = await fetch("/api/chat/ig/auto_collect", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username: target,
        conversation_id: State?.conversationId || null,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      throw new Error(data.detail || `HTTP ${resp.status}`);
    }
    if (data.ig_health) renderIgHealthPill(data.ig_health);
    closeInstagramSessionModal();
    if (typeof handleServerResponse === "function") {
      handleServerResponse(data);
    }
  } catch (err) {
    if (statusEl) {
      statusEl.style.color = "#ef4444";
      statusEl.textContent = `[FAIL] ${err.message}`;
    }
    refreshIgHealthPill();
  } finally {
    if (btn) {
      btn.textContent = "[RUN] Launch Scan";
    }
    refreshIgHealthPill();
  }
}

document.addEventListener("DOMContentLoaded", startIgHealthPolling);
