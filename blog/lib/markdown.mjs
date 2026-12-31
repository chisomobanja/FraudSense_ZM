// Small, dependency-free Markdown renderer for blog posts.
// Supports the subset the blog actually uses: headings (##–####),
// paragraphs, unordered/ordered lists, blockquotes, fenced code, horizontal
// rules, plus inline code, links, bold and italic. Raw HTML is escaped.

const HTML_ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" };

export function escapeHtml(value) {
  return String(value).replace(/[&<>"]/g, (ch) => HTML_ESCAPES[ch]);
}

function sanitizeUrl(raw) {
  const url = raw.trim();
  if (/^(https?:\/\/|mailto:)/i.test(url)) return url;
  if (/^\/(?!\/)/.test(url) || url.startsWith("#")) return url;
  return null;
}

function renderEmphasis(escaped) {
  return escaped
    .replace(/\*\*(?=\S)([\s\S]*?\S)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[^\w*])\*(?=\S)([^*]*?\S)\*(?![\w*])/g, "$1<em>$2</em>");
}

function renderLinks(escaped) {
  return escaped.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (match, label, url) => {
    const href = sanitizeUrl(url);
    if (!href) return match;
    const external = /^https?:\/\//i.test(href);
    const attrs = external ? ' target="_blank" rel="noopener noreferrer"' : "";
    return `<a href="${escapeHtml(href)}"${attrs}>${renderEmphasis(label)}</a>`;
  });
}

/** Render inline Markdown (no surrounding paragraph). */
export function renderInline(text) {
  const source = String(text);
  const parts = [];
  const codePattern = /`([^`]+)`/g;
  let lastIndex = 0;
  let match;
  while ((match = codePattern.exec(source))) {
    parts.push({ type: "text", value: source.slice(lastIndex, match.index) });
    parts.push({ type: "code", value: match[1] });
    lastIndex = match.index + match[0].length;
  }
  parts.push({ type: "text", value: source.slice(lastIndex) });

  return parts
    .map((part) => {
      if (part.type === "code") return `<code>${escapeHtml(part.value)}</code>`;
      return renderEmphasis(renderLinks(escapeHtml(part.value)));
    })
    .join("");
}

function isBlockStart(line) {
  return (
    /^(#{2,4})\s+/.test(line) ||
    /^```/.test(line) ||
    /^>\s?/.test(line) ||
    /^[-*+]\s+/.test(line) ||
    /^\d+[.)]\s+/.test(line) ||
    /^(-{3,}|\*{3,}|_{3,})$/.test(line)
  );
}

function renderList(items, ordered) {
  const tag = ordered ? "ol" : "ul";
  const body = items.map((item) => `  <li>${renderInline(item)}</li>`).join("\n");
  return `<${tag}>\n${body}\n</${tag}>`;
}

/** Render a block of Markdown into HTML. */
export function renderMarkdown(markdown) {
  const lines = String(markdown).replace(/\r\n?/g, "\n").split("\n");
  const blocks = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];
    const trimmed = line.trim();

    if (!trimmed) {
      i += 1;
      continue;
    }

    // Fenced code block
    if (/^```/.test(trimmed)) {
      const language = trimmed.slice(3).trim().replace(/[^\w-]/g, "");
      const code = [];
      i += 1;
      while (i < lines.length && !/^```/.test(lines[i].trim())) {
        code.push(lines[i]);
        i += 1;
      }
      i += 1; // closing fence
      const cls = language ? ` class="language-${language}"` : "";
      blocks.push(`<pre><code${cls}>${escapeHtml(code.join("\n"))}</code></pre>`);
      continue;
    }

    // Heading (the post title is the page's single h1, so bodies start at h2)
    const heading = /^(#{2,4})\s+(.+?)\s*#*$/.exec(trimmed);
    if (heading) {
      const level = heading[1].length;
      blocks.push(`<h${level}>${renderInline(heading[2])}</h${level}>`);
      i += 1;
      continue;
    }

    // Horizontal rule
    if (/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)) {
      blocks.push("<hr>");
      i += 1;
      continue;
    }

    // Blockquote -> styled callout
    if (/^>\s?/.test(trimmed)) {
      const quoteLines = [];
      while (i < lines.length && /^>\s?/.test(lines[i].trim())) {
        quoteLines.push(lines[i].trim().replace(/^>\s?/, ""));
        i += 1;
      }
      blocks.push(`<div class="quote">\n${renderMarkdown(quoteLines.join("\n"))}\n</div>`);
      continue;
    }

    // Unordered list
    if (/^[-*+]\s+/.test(trimmed)) {
      const items = [];
      while (i < lines.length && /^[-*+]\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^[-*+]\s+/, ""));
        i += 1;
      }
      blocks.push(renderList(items, false));
      continue;
    }

    // Ordered list
    if (/^\d+[.)]\s+/.test(trimmed)) {
      const items = [];
      while (i < lines.length && /^\d+[.)]\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+[.)]\s+/, ""));
        i += 1;
      }
      blocks.push(renderList(items, true));
      continue;
    }

    // Paragraph
    const paragraph = [];
    while (i < lines.length && lines[i].trim() && !isBlockStart(lines[i].trim())) {
      paragraph.push(lines[i].trim());
      i += 1;
    }
    blocks.push(`<p>${renderInline(paragraph.join(" "))}</p>`);
  }

  return blocks.join("\n");
}

/** Rough word count used for the "N min read" label. */
export function countWords(markdown) {
  const text = String(markdown)
    .replace(/```[\s\S]*?```/g, " ")
    .replace(/`[^`]*`/g, " ")
    .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
    .replace(/[#>*_]/g, " ");
  return text.split(/\s+/).filter((word) => /[A-Za-z0-9]/.test(word)).length;
}
