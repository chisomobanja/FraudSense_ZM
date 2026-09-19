// ── DOM refs ────────────────────────────────────────────────────────────
const lookupView = document.getElementById("lookupView");
const settingsView = document.getElementById("settingsView");
const phoneInput = document.getElementById("phoneInput");
const lookupBtn = document.getElementById("lookupBtn");
const resultCard = document.getElementById("resultCard");
const resultLoading = document.getElementById("resultLoading");
const resultContent = document.getElementById("resultContent");
const settingsBtn = document.getElementById("settingsBtn");
const backBtn = document.getElementById("backBtn");
const apiKeyInput = document.getElementById("apiKeyInput");
const saveApiKeyBtn = document.getElementById("saveApiKeyBtn");
const clearApiKeyBtn = document.getElementById("clearApiKeyBtn");
const apiKeyStatus = document.getElementById("apiKeyStatus");
const quickLookupClipboard = document.getElementById("quickLookupClipboard");
const quickReport = document.getElementById("quickReport");

// ── State ────────────────────────────────────────────────────────────────
let currentPhone = "";

// ── Init ─────────────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", async () => {
  const { apiKey } = await chrome.runtime.sendMessage({ action: "getApiKey" });
  if (apiKey) apiKeyInput.value = apiKey;
});

// ── Lookup ───────────────────────────────────────────────────────────────
async function performLookup(phone) {
  if (!phone || phone.trim().length < 5) {
    showResult({ error: "Enter a valid phone number (min 5 characters)" });
    return;
  }

  currentPhone = phone.trim();
  phoneInput.value = currentPhone;
  resultCard.classList.remove("hidden");
  resultLoading.classList.remove("hidden");
  resultContent.classList.add("hidden");
  resultContent.innerHTML = "";

  try {
    const data = await chrome.runtime.sendMessage({ action: "lookup", phone: currentPhone });
    showResult(data);
  } catch (err) {
    showResult({ error: err.message });
  }
}

function showResult(data) {
  resultLoading.classList.add("hidden");
  resultContent.classList.remove("hidden");

  if (data.error) {
    resultContent.innerHTML = `
      <div class="result-card">
        <p class="text-[#E8192C] text-sm font-semibold mb-1">Error</p>
        <p class="text-xs text-[#888]">${escapeHtml(data.error)}</p>
        <p class="text-[10px] text-[#555] mt-2">Make sure you have a valid API key configured in settings.</p>
      </div>
    `;
    return;
  }

  const confidence = ((Number(data.confidence_score) || 0) * 100).toFixed(0);
  const knownRisks = ["clean", "low", "medium", "high", "critical"];
  const riskLevel = knownRisks.includes(data.risk_level) ? data.risk_level : "clean";
  const riskLabel = riskLevel === "clean" ? "no verified reports" : `${riskLevel} risk`;
  const riskClass = `risk-${riskLevel}`;
  const categories = (data.categories || [])
    .map((c) => `<span class="cat-tag active">${escapeHtml(c.replace(/_/g, " "))}</span>`)
    .join("");

  resultContent.innerHTML = `
    <div class="result-card fade-in">
      <div class="flex items-center justify-between mb-3">
        <p class="text-xs font-bold text-[#888] uppercase tracking-wider">Lookup Result</p>
        <span class="${riskClass} text-[10px] font-bold uppercase">${escapeHtml(riskLabel)}</span>
      </div>
      <p class="font-mono text-sm text-[#E5E5E5] mb-3">${escapeHtml(data.phone_number)}</p>
      <div class="flex items-center gap-4 mb-3">
        <div>
          <p class="score ${riskClass}">${confidence}%</p>
          <p class="text-[9px] text-[#888] uppercase tracking-wider">Confidence</p>
        </div>
        <div class="text-right">
          <p class="text-lg font-bold text-[#E5E5E5]">${Number(data.report_count) || 0}</p>
          <p class="text-[9px] text-[#888] uppercase tracking-wider">Reports</p>
        </div>
        <div class="text-right">
          <p class="text-lg font-bold text-[#22c55e]">${Number(data.verified_count) || 0}</p>
          <p class="text-[9px] text-[#888] uppercase tracking-wider">Verified</p>
        </div>
      </div>
      ${categories ? `<div class="mb-3">${categories}</div>` : ""}
      <div class="pt-2 border-t border-[#333] flex gap-2">
        <button id="reportThisNumber" class="flex-1 py-1.5 bg-[#E8192C]/10 border border-[#E8192C]/30 text-[#E8192C] text-[9px] font-bold uppercase tracking-wider hover:bg-[#E8192C]/20 transition-colors">
          🚨 Report This
        </button>
        <button id="copyResult" class="py-1.5 px-3 border border-[#333] text-[#888] text-[9px] font-bold uppercase tracking-wider hover:text-[#E5E5E5] transition-colors">
          📋 Copy
        </button>
      </div>
    </div>
  `;

  document.getElementById("reportThisNumber")?.addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    // Previously fire-and-forget: users were never told whether the report was received.
    const result = await chrome.runtime.sendMessage({
      action: "submitReport",
      data: {
        phone_number: currentPhone,
        category: "mobile_money_fraud",
        description: "Reported via FraudSense browser extension",
      },
    });
    if (result && !result.error) {
      button.textContent = "Reported - thank you";
    } else {
      button.disabled = false;
      button.textContent = `Failed: ${(result && result.error) || "no response"}`;
    }
  });

  document.getElementById("copyResult")?.addEventListener("click", () => {
    const text = `FraudSense ZM — ${currentPhone}: ${confidence}% confidence, ${riskLabel}, ${Number(data.report_count) || 0} reports`;
    navigator.clipboard.writeText(text);
  });
}

// ── Event listeners ─────────────────────────────────────────────────────
lookupBtn.addEventListener("click", () => performLookup(phoneInput.value));
phoneInput.addEventListener("keydown", (e) => { if (e.key === "Enter") performLookup(phoneInput.value); });

quickLookupClipboard.addEventListener("click", async () => {
  try {
    const text = await navigator.clipboard.readText();
    performLookup(text);
  } catch {
    showResult({ error: "Cannot read clipboard. Paste the number manually." });
  }
});

quickReport.addEventListener("click", () => {
  const phone = phoneInput.value.trim();
  if (!phone) { showResult({ error: "Enter a phone number first" }); return; }
  const url = `https://fraudsense.zm/community/report?phone=${encodeURIComponent(phone)}`;
  chrome.tabs.create({ url });
});

settingsBtn.addEventListener("click", () => {
  lookupView.classList.add("hidden");
  settingsView.classList.remove("hidden");
});

backBtn.addEventListener("click", () => {
  settingsView.classList.add("hidden");
  lookupView.classList.remove("hidden");
});

saveApiKeyBtn.addEventListener("click", async () => {
  const key = apiKeyInput.value.trim();
  if (!key) { showApiKeyStatus("Enter an API key", "#E8192C"); return; }
  await chrome.runtime.sendMessage({ action: "setApiKey", apiKey: key });
  showApiKeyStatus("API key saved!", "#22c55e");
});

clearApiKeyBtn.addEventListener("click", async () => {
  await chrome.runtime.sendMessage({ action: "clearApiKey" });
  apiKeyInput.value = "";
  showApiKeyStatus("API key cleared", "#888");
});

function showApiKeyStatus(msg, color) {
  apiKeyStatus.textContent = msg;
  apiKeyStatus.style.color = color;
  apiKeyStatus.classList.remove("hidden");
  setTimeout(() => apiKeyStatus.classList.add("hidden"), 3000);
}

// ── Helpers ──────────────────────────────────────────────────────────────
function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}
