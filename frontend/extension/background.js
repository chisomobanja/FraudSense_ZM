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

// ── Lookup via background ────────────────────────────────────────────────
async function doLookup(phone, tabId) {
  const apiKey = (await chrome.storage.sync.get(STORAGE_KEY))[STORAGE_KEY];
  const headers = { "Content-Type": "application/json" };
  if (apiKey) headers["X-API-Key"] = apiKey;

  try {
    const apiBase = await getApiBase();
    const res = await fetch(`${apiBase}/community/lookup/${encodeURIComponent(phone)}`, { headers });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      chrome.tabs.sendMessage(tabId, {
        action: "lookupResult",
        phone,
        error: err.detail || `HTTP ${res.status}`,
      });
      return;
    }
    const data = await res.json();
    chrome.tabs.sendMessage(tabId, { action: "lookupResult", phone, data });
  } catch (err) {
    chrome.tabs.sendMessage(tabId, { action: "lookupResult", phone, error: err.message });
  }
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
  const apiKey = (await chrome.storage.sync.get(STORAGE_KEY))[STORAGE_KEY];
  const headers = { "Content-Type": "application/json" };
  if (apiKey) headers["X-API-Key"] = apiKey;

  try {
    const apiBase = await getApiBase();
    const res = await fetch(`${apiBase}/community/lookup/${encodeURIComponent(phone)}`, { headers });
    const data = await res.json();
    sendResponse(data);
  } catch (err) {
    sendResponse({ error: err.message });
  }
}

async function submitReport(data, sendResponse) {
  try {
    const apiBase = await getApiBase();
    const res = await fetch(`${apiBase}/community/reports`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    const result = await res.json();
    sendResponse(result);
  } catch (err) {
    sendResponse({ error: err.message });
  }
}
