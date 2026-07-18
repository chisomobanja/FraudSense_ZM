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
const PHONE_REGEX = /(\+?260\d{9}|\b09\d{8}|\b07\d{8}|\b01\d{8})/g;

function scanPageForPhones() {
  // Walk text nodes and wrap phone numbers
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null, false);
  const replacements = [];

  while (walker.nextNode()) {
    const node = walker.currentNode;
    const text = node.textContent || "";
    if (!text.match(PHONE_REGEX)) continue;
    if (node.parentElement?.closest("script, style, noscript, svg, code, pre")) continue;

    const parts = text.split(PHONE_REGEX);
    if (parts.length <= 1) continue;

    const fragment = document.createDocumentFragment();
    for (let i = 0; i < parts.length; i++) {
      if (PHONE_REGEX.test(parts[i])) {
        const span = document.createElement("span");
        span.textContent = parts[i];
        span.className = "fraudsense-phone";
        span.dataset.phone = parts[i];
        span.style.cssText = `
          cursor: pointer;
          border-bottom: 1px dashed #E8192C;
          transition: background 0.15s;
        `;
        span.addEventListener("mouseenter", (e) => {
          span.style.background = "rgba(232,25,44,0.08)";
          showTooltip(e.clientX, e.clientY, `
            <div style="display:flex;align-items:center;gap:6px;margin-bottom:4px;">
              <span style="font-weight:700;font-size:10px;color:#E8192C;">FRAUDSENSE ZM</span>
              <span style="font-size:9px;color:#888;">checking...</span>
            </div>
            <div style="font-family:monospace;font-size:11px;">${parts[i]}</div>
          `);

          // Async lookup
          chrome.runtime.sendMessage(
            { action: "lookup", phone: parts[i] },
            (data) => {
              if (!data || data.error) {
                showTooltip(e.clientX, e.clientY, `
                  <div style="display:flex;align-items:center;gap:6px;margin-bottom:4px;">
                    <span style="font-weight:700;font-size:10px;color:#E8192C;">FRAUDSENSE ZM</span>
                    <span style="font-size:9px;color:#888;">no data</span>
                  </div>
                  <div style="font-family:monospace;font-size:11px;">${parts[i]}</div>
                `);
                return;
              }
              const pct = (data.confidence_score * 100).toFixed(0);
              const riskColor = data.risk_level === "high" || data.risk_level === "critical" ? "#E8192C" : "#22c55e";
              showTooltip(e.clientX, e.clientY, `
                <div style="display:flex;align-items:center;gap:6px;margin-bottom:4px;">
                  <span style="font-weight:700;font-size:10px;color:#E8192C;">FRAUDSENSE ZM</span>
                  <span style="font-size:9px;color:${riskColor};font-weight:700;text-transform:uppercase;">${data.risk_level}</span>
                </div>
                <div style="font-family:monospace;font-size:11px;margin-bottom:4px;">${parts[i]}</div>
                <div style="font-size:20px;font-weight:700;color:${riskColor};">${pct}%</div>
                <div style="font-size:9px;color:#888;margin-top:2px;">${data.report_count} reports · ${data.verified_count} verified</div>
              `);
            }
          );
        });
        span.addEventListener("mouseleave", () => {
          span.style.background = "transparent";
          hideTooltip();
        });
        fragment.appendChild(span);
      } else {
        fragment.appendChild(document.createTextNode(parts[i]));
      }
    }
    replacements.push({ node, fragment });
  }

  // Apply replacements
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

// Re-scan DOM on dynamic changes (SPAs)
const observer = new MutationObserver(() => {
  if (!document.querySelector(".fraudsense-phone")) {
    scanPageForPhones();
  }
});
observer.observe(document.body, { childList: true, subtree: true });
