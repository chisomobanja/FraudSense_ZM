// HTML, RSS and sitemap templates for the FraudSense Labs blog.

import { SITE, absoluteUrl } from "./site.mjs";
import { escapeHtml } from "./markdown.mjs";

function xmlEscape(value) {
  return String(value).replace(/[&<>"']/g, (ch) => {
    switch (ch) {
      case "&": return "&amp;";
      case "<": return "&lt;";
      case ">": return "&gt;";
      case '"': return "&quot;";
      default: return "&apos;";
    }
  });
}

function head({
  title,
  description,
  canonicalPath,
  type = "website",
  ogTitle,
  image = SITE.ogImage,
  imageAlt = SITE.ogImageAlt,
  publishedTime,
  modifiedTime,
  cssHref,
  jsonLd,
  noindex = false,
}) {
  const canonical = absoluteUrl(canonicalPath);
  const socialImage = absoluteUrl(image);
  const socialTitle = ogTitle ?? title;
  const tags = [
    `<meta charset="utf-8">`,
    `<meta name="viewport" content="width=device-width, initial-scale=1">`,
    `<title>${escapeHtml(title)}</title>`,
    `<meta name="description" content="${escapeHtml(description)}">`,
    `<meta name="author" content="${escapeHtml(SITE.author)}">`,
    noindex ? `<meta name="robots" content="noindex, follow">` : "",
    `<meta name="theme-color" content="#e8192c">`,
    `<meta name="color-scheme" content="light">`,
    `<link rel="canonical" href="${escapeHtml(canonical)}">`,
    `<link rel="icon" href="/favicon.svg" type="image/svg+xml">`,
    `<link rel="apple-touch-icon" href="/apple-touch-icon.png">`,
    `<link rel="alternate" type="application/rss+xml" title="${escapeHtml(SITE.name)}" href="${escapeHtml(absoluteUrl(SITE.links.rss))}">`,
    `<meta property="og:site_name" content="${escapeHtml(SITE.shortName)}">`,
    `<meta property="og:locale" content="en_US">`,
    `<meta property="og:type" content="${type}">`,
    `<meta property="og:title" content="${escapeHtml(socialTitle)}">`,
    `<meta property="og:description" content="${escapeHtml(description)}">`,
    `<meta property="og:url" content="${escapeHtml(canonical)}">`,
    `<meta property="og:image" content="${escapeHtml(socialImage)}">`,
    `<meta property="og:image:width" content="${SITE.ogImageWidth}">`,
    `<meta property="og:image:height" content="${SITE.ogImageHeight}">`,
    `<meta property="og:image:alt" content="${escapeHtml(imageAlt)}">`,
    publishedTime ? `<meta property="article:published_time" content="${escapeHtml(publishedTime)}">` : "",
    modifiedTime ? `<meta property="article:modified_time" content="${escapeHtml(modifiedTime)}">` : "",
    `<meta name="twitter:card" content="summary_large_image">`,
    `<meta name="twitter:title" content="${escapeHtml(socialTitle)}">`,
    `<meta name="twitter:description" content="${escapeHtml(description)}">`,
    `<meta name="twitter:image" content="${escapeHtml(socialImage)}">`,
    `<meta name="twitter:image:alt" content="${escapeHtml(imageAlt)}">`,
    `<link rel="stylesheet" href="${escapeHtml(cssHref)}">`,
    jsonLd ? `<script type="application/ld+json">${JSON.stringify(jsonLd).replace(/</g, "\\u003c")}</script>` : "",
  ].filter(Boolean);
  return tags.join("\n    ");
}

function documentShell({ headTags, body }) {
  return `<!doctype html>
<html lang="${SITE.locale}">
  <head>
    ${headTags}
  </head>
  <body id="top">
    <a class="skip-link" href="#main">Skip to content</a>
    ${siteHeader()}
${body}
    ${siteFooter()}
  </body>
</html>
`;
}

function siteHeader() {
  return `    <header class="site-header">
      <div class="container">
        <a class="brand" href="/" aria-label="FraudSense Labs Blog home">
          <span class="brand-logo">FRAUDSENSE <span>LABS</span></span>
        </a>
        <nav class="nav" aria-label="Primary">
          <a href="${SITE.links.main}">Main Site</a>
          <a href="${SITE.links.research}">Research Matrix</a>
          <a href="${SITE.links.lookup}">Lookup</a>
          <a class="button primary" href="${SITE.links.contact}">Contact</a>
        </nav>
      </div>
    </header>`;
}

function siteFooter() {
  return `    <footer class="footer">
      <div class="container footer-top">
        <div>
          <strong>FRAUDSENSE LABS</strong><br>
          <small>${escapeHtml(SITE.tagline)}</small>
        </div>
        <nav class="footer-links" aria-label="Footer">
          <a href="${SITE.links.main}">Main Site</a>
          <a href="${SITE.links.research}">Research Matrix</a>
          <a href="${SITE.links.lookup}">Lookup</a>
          <a href="${SITE.links.rss}">RSS</a>
          <a href="${SITE.links.contact}">Contact</a>
        </nav>
      </div>
      <div class="container footer-bottom">
        <small>© ${new Date().getFullYear()} ${escapeHtml(SITE.author)}</small>
        <small><a href="#top">Back to top ↑</a></small>
      </div>
    </footer>`;
}

function storyCard(post) {
  return `          <article class="story-card">
            <div class="story-meta">
              <span class="avatar small" aria-hidden="true">FS</span>
              <span>${escapeHtml(SITE.author)}</span>
              <time datetime="${post.date}">${escapeHtml(post.dateDisplay)}</time>
              <span>${post.readingTime} min read</span>
            </div>
            <h2><a href="${post.url}">${escapeHtml(post.title)}</a></h2>
            <p>${escapeHtml(post.description)}</p>
            <div class="story-footer">
              <span>${escapeHtml(post.category)}</span>
              <a href="${post.url}" aria-label="Read article: ${escapeHtml(post.title)}">Read article</a>
            </div>
          </article>`;
}

export function renderHomePage({ posts, cssHref }) {
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "Blog",
    name: SITE.name,
    description: SITE.description,
    url: absoluteUrl("/"),
    inLanguage: SITE.locale,
    publisher: { "@type": "Organization", name: SITE.author, url: SITE.links.main },
    blogPost: posts.map((post) => ({
      "@type": "BlogPosting",
      headline: post.title,
      description: post.description,
      url: post.absUrl,
      datePublished: post.dateISO,
      dateModified: post.modifiedISO,
      author: { "@type": "Organization", name: SITE.author, url: SITE.links.main },
    })),
  };

  const headTags = head({
    title: SITE.homeTitle,
    description: SITE.description,
    canonicalPath: "/",
    ogTitle: SITE.homeTitle,
    cssHref,
    jsonLd,
  });

  const topics = SITE.topics.map((topic) => `            <span>${escapeHtml(topic)}</span>`).join("\n");

  return documentShell({
    headTags,
    body: `    <main id="main" class="medium-shell">
      <div class="container medium-layout">
        <aside class="writer-rail">
          <div class="avatar" aria-hidden="true">FS</div>
          <h2>${escapeHtml(SITE.author)}</h2>
          <p>${escapeHtml(SITE.tagline)}</p>
          <a href="${SITE.links.research}">Research matrix</a>
        </aside>

        <section class="feed" aria-label="Latest posts">
          <header class="feed-header">
            <div class="eyebrow">${escapeHtml(SITE.author)}</div>
            <h1>${escapeHtml(SITE.homeHeading)}</h1>
            <p>${escapeHtml(SITE.homeIntro)}</p>
          </header>

          <div class="topic-row" aria-label="Topics">
${topics}
          </div>

${posts.map(storyCard).join("\n\n")}
        </section>
      </div>
    </main>`,
  });
}

export function renderPostPage(post, { cssHref }) {
  const pageTitle = `${post.title} | ${SITE.author} Blog`;
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "BlogPosting",
    headline: post.title,
    description: post.description,
    datePublished: post.dateISO,
    dateModified: post.modifiedISO,
    mainEntityOfPage: { "@type": "WebPage", "@id": post.absUrl },
    url: post.absUrl,
    image: absoluteUrl(SITE.ogImage),
    articleSection: post.category,
    inLanguage: SITE.locale,
    author: { "@type": "Organization", name: SITE.author, url: SITE.links.main },
    publisher: {
      "@type": "Organization",
      name: SITE.author,
      url: SITE.links.main,
      logo: { "@type": "ImageObject", url: absoluteUrl("/apple-touch-icon.png"), width: 180, height: 180 },
    },
  };

  const headTags = head({
    title: pageTitle,
    description: post.description,
    canonicalPath: post.url,
    type: "article",
    ogTitle: post.title,
    publishedTime: post.dateISO,
    modifiedTime: post.modifiedISO,
    cssHref,
    jsonLd,
  });

  return documentShell({
    headTags,
    body: `    <main id="main" class="post-shell">
      <div class="container">
        <a class="back-link" href="/">← Back to the blog</a>
        <article>
          <header class="post-hero">
            <div class="eyebrow"><time datetime="${post.date}">${escapeHtml(post.dateDisplay)}</time> · ${escapeHtml(post.category)} · ${post.readingTime} min read</div>
            <h1>${escapeHtml(post.title)}</h1>
            <p>${post.ledeHtml}</p>
          </header>

          <div class="post-body">
${post.bodyHtml}
          </div>
        </article>

        <footer class="post-footer">
          <a href="/">← Back to all posts</a>
          <a href="${SITE.links.rss}">Subscribe via RSS</a>
        </footer>
      </div>
    </main>`,
  });
}

export function renderNotFoundPage({ cssHref }) {
  const headTags = head({
    title: `Page not found | ${SITE.author} Blog`,
    description: "The page you were looking for does not exist or has moved.",
    canonicalPath: "/404.html",
    cssHref,
    noindex: true,
  });

  return documentShell({
    headTags,
    body: `    <main id="main" class="post-shell">
      <div class="container">
        <section class="not-found">
          <div class="eyebrow">Error 404</div>
          <h1>Page not found</h1>
          <p>The page you were looking for does not exist or has moved.</p>
          <p><a class="button primary" href="/">Back to the blog</a></p>
        </section>
      </div>
    </main>`,
  });
}

export function renderRss(posts) {
  const sorted = [...posts].sort((a, b) => b.dateObj - a.dateObj);
  const lastBuild = sorted[0]?.dateObj ?? new Date();
  const items = sorted
    .map(
      (post) => `    <item>
      <title>${xmlEscape(post.title)}</title>
      <link>${xmlEscape(post.absUrl)}</link>
      <guid isPermaLink="true">${xmlEscape(post.absUrl)}</guid>
      <pubDate>${xmlEscape(post.rssDate)}</pubDate>
      <category>${xmlEscape(post.category)}</category>
      <description>${xmlEscape(post.description)}</description>
    </item>`
    )
    .join("\n");

  return `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>${xmlEscape(SITE.name)}</title>
    <link>${xmlEscape(absoluteUrl("/"))}</link>
    <atom:link href="${xmlEscape(absoluteUrl(SITE.links.rss))}" rel="self" type="application/rss+xml" />
    <description>${xmlEscape(SITE.description)}</description>
    <language>${SITE.locale}</language>
    <lastBuildDate>${xmlEscape(lastBuild.toUTCString())}</lastBuildDate>
    <image>
      <url>${xmlEscape(absoluteUrl("/apple-touch-icon.png"))}</url>
      <title>${xmlEscape(SITE.name)}</title>
      <link>${xmlEscape(absoluteUrl("/"))}</link>
      <width>180</width>
      <height>180</height>
    </image>
${items}
  </channel>
</rss>
`;
}

export function renderSitemap(posts) {
  const latest = posts.reduce((max, post) => (post.date > max ? post.date : max), "");
  const entries = [
    `  <url>\n    <loc>${xmlEscape(absoluteUrl("/"))}</loc>\n    <lastmod>${latest}</lastmod>\n  </url>`,
    ...posts.map(
      (post) =>
        `  <url>\n    <loc>${xmlEscape(post.absUrl)}</loc>\n    <lastmod>${post.modifiedDate ?? post.date}</lastmod>\n  </url>`
    ),
  ].join("\n");

  return `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${entries}
</urlset>
`;
}

export function renderRobots() {
  return `User-agent: *
Allow: /

Sitemap: ${absoluteUrl("/sitemap.xml")}
`;
}
