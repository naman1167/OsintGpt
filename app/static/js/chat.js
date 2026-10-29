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
  selectedDepth: 1,       // 1 | 2 | 3 | 4
  selectedScope: "all",
  lastTargetQuery: "",
  extractedClues: [],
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
  wireComposer();
  wireAttach();
  autoGrowTextarea();
  setStatus("ready", "READY");
});

// ────────────────────────────────────────────────────────────────
// Composer wiring
// ────────────────────────────────────────────────────────────────
function wireComposer() {
  Dom.sendBtn.addEventListener("click", handleSend);

  Dom.textarea.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  });

  Dom.textarea.addEventListener("input", () => {
    Dom.sendBtn.disabled = Dom.textarea.value.trim() === "" || State.inputLocked;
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
async function startConversation(text) {
  State.lastTargetQuery = text;
  lockInput("Analyzing clues…");

  const typingId = appendTyping();

  try {
    const res = await postJson("/api/chat/conversations", { initial_message: text });
    removeElement(typingId);

    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    State.conversationId = data.conversation_id;

    await handleServerResponse(data);
  } catch (err) {
    removeElement(typingId);
    appendErrorMessage("Failed to start investigation: " + err.message);
    unlockInput();
  }
}

async function continueConversation(text) {
  State.lastTargetQuery = text;
  lockInput("Processing…");
  const typingId = appendTyping();

  try {
    const res = await postJson(
      `/api/chat/conversations/${State.conversationId}/messages`,
      { content: text }
    );
    removeElement(typingId);

    if (res.status === 404) {
      State.conversationId = null;
      await startConversation(text);
      return;
    }

    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    await handleServerResponse(data);
  } catch (err) {
    removeElement(typingId);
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
  avatar.textContent = "OG";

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
    "⚡ Pinging 750+ Social & Developer Registries for matching handles...",
    "📧 Querying Holehe 120+ Email Gateways (Instagram, Google, Spotify, Microsoft)...",
    "📱 Querying Telecom HLR, Circle & Active WhatsApp Endpoint...",
    "🔍 Scanning Public Search Dorks & Breach Paste Archives...",
    "🔗 Cross-Referencing Multi-Hop Entity Identifiers & Identity Graph...",
    "🌐 Synthesizing High-Density Verified Intelligence Dossier..."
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
    titleEl.textContent = "[ ✓ RECONNAISSANCE PROBES COMPLETE ]";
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
          cleanTarget = (c.value || c.masked).replace(/^@/, "").trim();
        }
      }
    }
  }
  if (!cleanTarget) {
    cleanTarget = (State.lastTargetQuery || "target").replace(/^@/, "").trim();
  }
  if (allTargets.length === 0) {
    allTargets.push({ type: "target", val: cleanTarget });
  }

  // 2. Launch Cyber Radar Finding Animation with active targets
  const findingAnimId = appendFindingAnimation(allTargets);

  // 3. Launch Inline Live Streaming Recon Matrix directly in Chat Stream
  launchInlineLiveScan(allTargets, chosenDepth);

  // 4. Post approval to backend agent loop (running background tools & Gemini synthesis)
  lockInput(`Running Depth ${chosenDepth} Multi-Vector Investigation…`);

  try {
    const res = await postJson(
      `/api/chat/conversations/${State.conversationId}/approve`,
      { approved: true, search_depth: chosenDepth }
    );
    completeFindingAnimation(findingAnimId);

    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    await handleServerResponse(data);
  } catch (err) {
    completeFindingAnimation(findingAnimId);
    appendErrorMessage("Approval error: " + err.message);
    unlockInput();
  }
}

async function handleStop() {
  if (!State.conversationId) return;
  clearPoll();
  try {
    await postJson(`/api/chat/conversations/${State.conversationId}/stop`, {});
  } catch (_) {}
  appendMessage("ai", "[PAUSED] Investigation paused. You can continue by sending a new message.");
  unlockInput();
  setStatus("ready", "PAUSED");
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
  lockInput("Analyzing file locally…");
  const typingId = appendTyping();

  try {
    const fd = new FormData();
    fd.append("file", file);
    const res = await fetch(`/api/chat/conversations/${State.conversationId}/attach`, {
      method: "POST",
      body: fd,
    });
    removeElement(typingId);

    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    await handleServerResponse(data);
  } catch (err) {
    removeElement(typingId);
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
// DOM helpers — renderers (NO EMOJIS)
// ────────────────────────────────────────────────────────────────
function appendMessage(role, text) {
  const isAI = role === "ai";
  const row  = document.createElement("div");
  row.className = `message-row ${role}`;

  const avatar = document.createElement("div");
  avatar.className = `message-avatar ${isAI ? "ai-avatar" : "user-avatar"}`;
  avatar.textContent = isAI ? "OG" : "YOU";

  const bubble = document.createElement("div");
  bubble.className = "message-bubble";
  bubble.innerHTML = renderMarkdown(text);

  row.appendChild(avatar);
  row.appendChild(bubble);
  Dom.stream.appendChild(row);
  scrollBottom();
  return row;
}

function appendTyping() {
  const id  = "typing-" + Date.now();
  const row = document.createElement("div");
  row.className = "message-row ai";
  row.id = id;

  const avatar = document.createElement("div");
  avatar.className = "message-avatar ai-avatar";
  avatar.textContent = "OG";

  const bubble = document.createElement("div");
  bubble.className = "message-bubble";
  bubble.innerHTML = `<div class="typing-indicator">
    <div class="typing-dot"></div>
    <div class="typing-dot"></div>
    <div class="typing-dot"></div>
  </div>`;

  row.appendChild(avatar);
  row.appendChild(bubble);
  Dom.stream.appendChild(row);
  scrollBottom();
  return id;
}

function appendErrorMessage(text) {
  const row = document.createElement("div");
  row.className = "message-row ai";

  const avatar = document.createElement("div");
  avatar.className = "message-avatar ai-avatar";
  avatar.textContent = "OG";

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
  avatar.textContent = "OG";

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
  avatar.textContent = "OG";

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
  const clean = handle.replace(/^@/, "").trim();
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
    targets = [{ type: "username", val: (State.lastTargetQuery || "target").replace(/^@/, "").trim() }];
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
  avatar.textContent = "OG";

  const scannerId = "scanner-" + Date.now();
  const card = document.createElement("div");
  card.className = "inline-scanner-card";
  card.id = scannerId;

  function getTitleForTarget(t) {
    if (t.type === "phone") return `[ LIVE TELECOM MATRIX: ${escapeHtml(t.val)} ]`;
    if (t.type === "email") return `[ LIVE EMAIL RECON MATRIX: ${escapeHtml(t.val)} ]`;
    return `[ LIVE STREAMING RECON MATRIX: @${escapeHtml(t.val.replace(/^@/, ''))} ]`;
  }

  // Render selector switcher tabs if multiple targets exist
  let switcherTabsHtml = "";
  if (targets.length > 1) {
    let tabsBtns = "";
    targets.forEach((t, idx) => {
      const icon = t.type === "phone" ? "📱" : (t.type === "email" ? "📧" : "👤");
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
        logEl.innerHTML = `<span style="color:var(--emerald);font-weight:700">[✓ ALL ${targets.length} TARGET VECTORS SCANNED]</span> Total ${cumulativeHits} verified endpoint(s) mapped across ${cumulativeScanned} registries.`;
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
      const icon = target.type === "phone" ? "📱" : (target.type === "email" ? "📧" : "👤");
      targetHeader.innerHTML = `${icon} TARGET VECTOR [${target.type.toUpperCase()}]: ${escapeHtml(target.val)}`;
      gridEl.appendChild(targetHeader);
    }

    const cleanVal = target.type === "username" ? target.val.replace(/^@/, "").trim() : target.val.trim();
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
                [ 🔍 Pivot: ${escapeHtml(prof.display_name || cleanVal)} ]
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
            tabStatus.textContent = `✓ ${targetHits} HITS`;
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
        tabStatus.textContent = `✓ ${targetHits} HITS`;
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
  const row = document.createElement("div");
  row.className = "message-row ai";

  const avatar = document.createElement("div");
  avatar.className = "message-avatar ai-avatar";
  avatar.textContent = "OG";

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
      <div class="osintgram-hub-title">📸 [OSINTGRAM INSTAGRAM HUB: @${escapeHtml(username)}]</div>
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
  lockInput(`Running Osintgram ${command}…`);
  const typingId = appendTyping();

  try {
    const res = await postJson(`/api/chat/conversations/${State.conversationId}/osintgram`, {
      command: command,
      username: username
    });
    removeElement(typingId);
    unlockInput();
    if (!res.ok) throw new Error(await res.text());
    const data = await res.json();
    await handleServerResponse(data);
  } catch (err) {
    removeElement(typingId);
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
    avatar.textContent = "OG";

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
    const status = a.status || "idle";
    const icon   = statusIcon(status);
    const badgeColor = badgeStyle(status);

    const arow = document.createElement("div");
    arow.className = "activity-row";
    arow.innerHTML = `
      <div class="activity-icon ${status}">${icon}</div>
      <div class="activity-label">${escapeHtml(a.label)}</div>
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
  avatar.textContent = "OG";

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
      <button class="btn btn-outline btn-sm" onclick="exportReport('markdown')">[ 📥 EXPORT MARKDOWN ]</button>
      <button class="btn btn-outline btn-sm" onclick="exportReport('json')">[ 📄 EXPORT RAW JSON ]</button>
      <button class="btn btn-ghost btn-sm" onclick="exportReport('copy')">[ 📋 COPY BRIEFING ]</button>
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
function lockInput(label = "Working…") {
  State.inputLocked = true;
  Dom.sendBtn.disabled = true;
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
  Dom.sendBtn.disabled = Dom.textarea.value.trim() === "";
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
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  Dom.toasts.appendChild(el);
  setTimeout(() => el.remove(), 4000);
}

// ────────────────────────────────────────────────────────────────
// Utility helpers
// ────────────────────────────────────────────────────────────────
async function postJson(url, body) {
  return fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

function removeElement(id) {
  const el = document.getElementById(id);
  if (el) el.remove();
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
  if (typeof str !== "string") str = String(str || "");
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderMarkdown(text) {
  if (!text) return "";
  if (typeof marked !== "undefined" && typeof marked.parse === "function") {
    try {
      return marked.parse(text, { breaks: true, gfm: true });
    } catch (e) {
      console.warn("marked.parse error, falling back:", e);
    }
  }
  let s = escapeHtml(text);
  s = s.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  s = s.replace(/\*(.+?)\*/g, "<em>$1</em>");
  s = s.replace(/`([^`]+)`/g, "<code>$1</code>");
  s = s.replace(/\n/g, "<br>");
  return s;
}

function statusIcon(status) {
  const icons = { complete: "[OK]", running: "[...]", warning: "[!]", blocked: "[X]", idle: "[-]" };
  return icons[status] || "[-]";
}

function badgeStyle(status) {
  const styles = {
    complete: "background:var(--emerald-dim);color:var(--emerald)",
    running:  "background:var(--cyan-dim);color:var(--cyan)",
    warning:  "background:var(--amber-dim);color:var(--amber)",
    blocked:  "background:var(--red-dim);color:var(--red)",
    idle:     "background:var(--slate-dim);color:var(--text-muted)",
  };
  return styles[status] || styles.idle;
}
