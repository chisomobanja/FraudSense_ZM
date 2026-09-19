const DEFAULT_API_BASE = "https://api.fraudsense.zm/api/v1";
const DEV_API_BASE = "http://localhost:8000/api/v1";
const STORAGE_KEY = "fraudsense_api_key";
const CONFIG_KEY = "fraudsense_config";

async function getApiBase() {
  const config = (await chrome.storage.sync.get(CONFIG_KEY))[CONFIG_KEY] || {};
  return config.apiBase || DEFAULT_API_BASE;
}

// ── Context menu: right-click phone numbers ──────────────────────────────
chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: "lookup-phone",
    title: 'Look up "%s" on FraudSense',
    contexts: ["selection"],
  });

  chrome.contextMenus.create({
    id: "report-phone",
    title: 'Report "%s" as scam on FraudSense',
    contexts: ["selection"],
  });
});

chrome.contextMenus.onClicked.addListener((info, tab) => {
  const phone = info.selectionText?.trim();
  if (!phone) return;

  if (info.menuItemId === "lookup-phone") {
    doLookup(phone, tab?.id);
  } else if (info.menuItemId === "report-phone") {
    chrome.tabs.sendMessage(tab?.id, {
      action: "openReportForm",
      phone,
    });
  }
});

// ── Lookup ───────────────────────────────────────────────────────────────
// Every lookup counts against the key's daily quota (free tier: 100), and hovering
// over a page full of numbers would burn it in minutes, so cache results briefly.
const LOOKUP_TTL_MS = 10 * 60 * 1000;
const lookupCache = new Map();

function normalizePhone(phone) {
  return String(phone || "").replace(/[\s\-()]/g, "");
}

async function lookupPhone(rawPhone) {
  const phone = normalizePhone(rawPhone);
  if (!phone) return { error: "No phone number provided" };

  const cached = lookupCache.get(phone);
  if (cached && Date.now() - cached.at < LOOKUP_TTL_MS) return cached.result;

  const apiKey = (await chrome.storage.sync.get(STORAGE_KEY))[STORAGE_KEY];
  const headers = { "Content-Type": "application/json" };
  if (apiKey) headers["X-API-Key"] = apiKey;

  try {
    const apiBase = await getApiBase();
    const res = await fetch(`${apiBase}/community/lookup/${encodeURIComponent(phone)}`, { headers });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) {
      // Errors (bad key, quota exhausted) come back as {detail}; without this the UI
      // rendered "NaN% undefined" and looked like a clean result.
      const detail = typeof body.detail === "string" ? body.detail : `HTTP ${res.status}`;
      return { error: detail };
    }
    const result = { data: body };
    lookupCache.set(phone, { at: Date.now(), result });
    return result;
  } catch (err) {
    return { error: err.message };
  }
}

async function doLookup(phone, tabId) {
  const { data, error } = await lookupPhone(phone);
  chrome.tabs.sendMessage(tabId, { action: "lookupResult", phone, ...(error ? { error } : { data }) });
}

// ── Listen for messages from popup ───────────────────────────────────────
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.action === "lookup") {
    doLookupFromPopup(msg.phone, sendResponse);
    return true; // keep channel open for async response
  }
  if (msg.action === "submitReport") {
    submitReport(msg.data, sendResponse);
    return true;
  }
  if (msg.action === "getApiKey") {
    chrome.storage.sync.get(STORAGE_KEY, (result) => {
      sendResponse({ apiKey: result[STORAGE_KEY] || null });
    });
    return true;
  }
  if (msg.action === "setApiKey") {
    chrome.storage.sync.set({ [STORAGE_KEY]: msg.apiKey }, () => {
      sendResponse({ success: true });
    });
    return true;
  }
  if (msg.action === "clearApiKey") {
    chrome.storage.sync.remove(STORAGE_KEY, () => {
      sendResponse({ success: true });
    });
    return true;
  }
  if (msg.action === "getConfig") {
    chrome.storage.sync.get(CONFIG_KEY, (result) => {
      sendResponse(result[CONFIG_KEY] || {});
    });
    return true;
  }
  if (msg.action === "setConfig") {
    chrome.storage.sync.set({ [CONFIG_KEY]: msg.config }, () => {
      sendResponse({ success: true });
    });
    return true;
  }
});

async function doLookupFromPopup(phone, sendResponse) {
  const { data, error } = await lookupPhone(phone);
  sendResponse(error ? { error } : data);
}

async function submitReport(data, sendResponse) {
  try {
    const apiBase = await getApiBase();
    const res = await fetch(`${apiBase}/community/reports`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    const result = await res.json().catch(() => ({}));
    if (!res.ok) {
      const detail = typeof result.detail === "string" ? result.detail : `HTTP ${res.status}`;
      sendResponse({ error: detail });
      return;
    }
    sendResponse(result);
  } catch (err) {
    sendResponse({ error: err.message });
  }
}
