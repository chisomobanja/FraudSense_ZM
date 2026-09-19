// ── Tooltip for lookup results ──────────────────────────────────────────
let tooltipEl = null;

function createTooltip() {
  tooltipEl = document.createElement("div");
  tooltipEl.id = "fraudsense-tooltip";
  tooltipEl.style.cssText = `
    position: fixed;
    z-index: 2147483647;
    background: #0E0E0E;
    border: 1px solid #333;
    border-radius: 4px;
    padding: 10px 12px;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    font-size: 11px;
    color: #E5E5E5;
    max-width: 280px;
    box-shadow: 0 4px 12px rgba(0,0,0,0.5);
    display: none;
    pointer-events: none;
    line-height: 1.4;
  `;
  document.body.appendChild(tooltipEl);
}

function showTooltip(x, y, html) {
  if (!tooltipEl) createTooltip();
  tooltipEl.innerHTML = html;
  tooltipEl.style.display = "block";

  // Position near cursor but keep on screen
  const w = tooltipEl.offsetWidth;
  const h = tooltipEl.offsetHeight;
  let left = x + 12;
  let top = y + 12;

  if (left + w > window.innerWidth) left = x - w - 12;
  if (top + h > window.innerHeight) top = y - h - 12;
  if (left < 0) left = 4;
  if (top < 0) top = 4;

  tooltipEl.style.left = `${left}px`;
  tooltipEl.style.top = `${top}px`;
}

function hideTooltip() {
  if (tooltipEl) tooltipEl.style.display = "none";
}

// ── Phone number detection ──────────────────────────────────────────────
// Zambian numbers as people actually write them: 0971234567, 097 123 4567,
// 097-123-4567, +260 97 1234567, +260971234567. Every separator variant must match or
// scam numbers pasted with spaces are never checked.
const PHONE_PATTERN = "(?<![\\d])(?:\\+?260[\\s-]?|0)[1279](?:[\\s-]?\\d){8}(?!\\d)";
const SKIP_SELECTOR = "script, style, noscript, svg, code, pre, textarea, input, [contenteditable], .fraudsense-phone";

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = String(str ?? "");
  return div.innerHTML;
}

const RISK_STYLES = {
  critical: { color: "#E8192C", label: "HIGH RISK" },
  high: { color: "#E8192C", label: "HIGH RISK" },
  medium: { color: "#f59e0b", label: "MEDIUM RISK" },
  low: { color: "#f59e0b", label: "REPORTED" },
  // "clean" only means no verified report exists yet -- not that the number is safe.
  clean: { color: "#888", label: "NO VERIFIED REPORTS" },
};

function tooltipHeader(label, color) {
  return `
    <div style="display:flex;align-items:center;gap:6px;margin-bottom:4px;">
      <span style="font-weight:700;font-size:10px;color:#E8192C;">FRAUDSENSE ZM</span>
      <span style="font-size:9px;color:${color};font-weight:700;">${escapeHtml(label)}</span>
    </div>`;
}

function renderLookup(phone, response) {
  const number = `<div style="font-family:monospace;font-size:11px;margin-bottom:4px;">${escapeHtml(phone)}</div>`;
  if (!response || response.error) {
    const reason = response && response.error ? response.error : "no response";
    return tooltipHeader("LOOKUP FAILED", "#f59e0b") + number +
      `<div style="font-size:10px;color:#888;">${escapeHtml(reason)} — do not assume this number is safe.</div>`;
  }
  const style = RISK_STYLES[response.risk_level] || RISK_STYLES.clean;
  const pct = Math.round((Number(response.confidence_score) || 0) * 100);
  return tooltipHeader(style.label, style.color) + number + `
    <div style="font-size:20px;font-weight:700;color:${style.color};">${pct}%</div>
    <div style="font-size:9px;color:#888;margin-top:2px;">${Number(response.report_count) || 0} reports · ${Number(response.verified_count) || 0} verified</div>`;
}

let hoverToken = 0;

function attachHover(span, phone) {
  span.addEventListener("mouseenter", (e) => {
    const token = ++hoverToken;
    span.style.background = "rgba(232,25,44,0.08)";
    showTooltip(e.clientX, e.clientY, tooltipHeader("checking...", "#888") +
      `<div style="font-family:monospace;font-size:11px;">${escapeHtml(phone)}</div>`);
    chrome.runtime.sendMessage({ action: "lookup", phone }, (response) => {
      // A slow reply must not pop the tooltip back up after the pointer has left.
      if (token !== hoverToken) return;
      if (chrome.runtime.lastError) {
        showTooltip(e.clientX, e.clientY, renderLookup(phone, { error: chrome.runtime.lastError.message }));
        return;
      }
      showTooltip(e.clientX, e.clientY, renderLookup(phone, response));
    });
  });
  span.addEventListener("mouseleave", () => {
    hoverToken++;
    span.style.background = "transparent";
    hideTooltip();
  });
}

function scanPageForPhones() {
  if (!document.body) return;
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null, false);
  const replacements = [];

  while (walker.nextNode()) {
    const node = walker.currentNode;
    const text = node.textContent || "";
    if (text.length < 10 || node.parentElement?.closest(SKIP_SELECTOR)) continue;

    // Fresh RegExp per node: a shared /g regex keeps lastIndex between .test() calls
    // and silently skips every other number.
    const matches = [...text.matchAll(new RegExp(PHONE_PATTERN, "g"))];
    if (!matches.length) continue;

    const fragment = document.createDocumentFragment();
    let cursor = 0;
    for (const match of matches) {
      if (match.index > cursor) fragment.appendChild(document.createTextNode(text.slice(cursor, match.index)));
      const phone = match[0];
      const span = document.createElement("span");
      span.textContent = phone;
      span.className = "fraudsense-phone";
      span.dataset.phone = phone;
      span.style.cssText = "cursor:pointer;border-bottom:1px dashed #E8192C;transition:background 0.15s;";
      attachHover(span, phone);
      fragment.appendChild(span);
      cursor = match.index + phone.length;
    }
    if (cursor < text.length) fragment.appendChild(document.createTextNode(text.slice(cursor)));
    replacements.push({ node, fragment });
  }

  for (const { node, fragment } of replacements) {
    node.parentNode?.replaceChild(fragment, node);
  }
}

// ── Listen for messages from background ─────────────────────────────────
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.action === "lookupResult") {
    // Could highlight specific elements, etc.
    if (msg.error) {
      console.log(`[FraudSense] Lookup failed for ${msg.phone}: ${msg.error}`);
    }
  }
  if (msg.action === "openReportForm") {
    const url = `https://fraudsense.zm/community/report?phone=${encodeURIComponent(msg.phone)}`;
    window.open(url, "_blank");
  }
});

// ── Init ─────────────────────────────────────────────────────────────────
if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", scanPageForPhones);
} else {
  scanPageForPhones();
}

// Re-scan DOM on dynamic changes (SPAs, chat apps, infinite feeds). Debounced so bursts
// of mutations trigger one scan; numbers already wrapped are skipped by SKIP_SELECTOR.
// (The old guard -- only scan when no number had been found yet -- meant content loaded
// after the first hit was never checked.)
let scanTimer = null;
const observer = new MutationObserver(() => {
  clearTimeout(scanTimer);
  scanTimer = setTimeout(scanPageForPhones, 500);
});
observer.observe(document.body, { childList: true, subtree: true });
