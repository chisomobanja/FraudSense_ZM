#!/usr/bin/env node
// Zero-dependency static site generator for the FraudSense Labs blog.
//
//   node build.mjs      -> writes the complete site to blog/dist/
//   npm run preview     -> builds, then serves dist/ at http://localhost:4173
//
// Posts live in content/posts/*.md with a small front-matter block.
// Shared assets live in static/. Nothing else needs editing to publish.

import { createHash } from "node:crypto";
import { cpSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { countWords, renderInline, renderMarkdown } from "./lib/markdown.mjs";
import { SITE, absoluteUrl } from "./lib/site.mjs";
import {
  renderHomePage,
  renderNotFoundPage,
  renderPostPage,
  renderRobots,
  renderRss,
  renderSitemap,
} from "./lib/templates.mjs";

const ROOT = dirname(fileURLToPath(import.meta.url));
const POSTS_DIR = join(ROOT, "content", "posts");
const STATIC_DIR = join(ROOT, "static");
const DIST_DIR = join(ROOT, "dist");
const WORDS_PER_MINUTE = 180;

const dateFormatter = new Intl.DateTimeFormat("en-US", {
  year: "numeric",
  month: "long",
  day: "numeric",
  timeZone: "UTC",
});

function fail(message) {
  throw new Error(`[blog] ${message}`);
}

function parseFrontMatter(raw, filename) {
  const text = raw.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
  const match = /^---\n([\s\S]*?)\n---\n?([\s\S]*)$/.exec(text);
  if (!match) fail(`${filename}: missing front matter block (--- ... ---)`);

  const data = {};
  const lines = match[1].split("\n");
  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index].trim();
    if (!line || line.startsWith("#")) continue;
    const pair = /^([A-Za-z][\w-]*):\s*(.*)$/.exec(line);
    if (!pair) fail(`${filename}: cannot parse front matter line ${index + 2}: ${line}`);
    const key = pair[1];
    let value = pair[2].trim();
    if (
      (value.startsWith('"') && value.endsWith('"')) ||
      (value.startsWith("'") && value.endsWith("'"))
    ) {
      value = value.slice(1, -1).replace(/\\"/g, '"').replace(/\\'/g, "'");
    }
    if (Object.prototype.hasOwnProperty.call(data, key)) {
      fail(`${filename}: duplicate front matter key "${key}"`);
    }
    data[key] = value;
  }

  return { data, body: match[2].trim() };
}

function parseDate(value, filename, field) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    fail(`${filename}: "${field}" must be a date in YYYY-MM-DD format (got "${value}")`);
  }
  const date = new Date(`${value}T00:00:00Z`);
  if (Number.isNaN(date.getTime()) || date.toISOString().slice(0, 10) !== value) {
    fail(`${filename}: "${field}" is not a valid calendar date (got "${value}")`);
  }
  return date;
}

function normalizePost(filename, raw) {
  const { data, body } = parseFrontMatter(raw, filename);
  if (data.draft === "true") return null;

  const base = filename.replace(/\.md$/i, "");
  const slug = data.slug || base;
  if (!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(slug)) {
    fail(`${filename}: slug "${slug}" must be lowercase letters, digits and hyphens`);
  }

  for (const field of ["title", "description", "date", "category"]) {
    if (!data[field]) fail(`${filename}: missing required front matter field "${field}"`);
  }
  if (!body) fail(`${filename}: post body is empty`);

  const date = data.date;
  const dateObj = parseDate(date, filename, "date");
  const modifiedDate = data.updated || date;
  const modifiedObj = parseDate(modifiedDate, filename, "updated");
  const lede = data.lede || data.description;

  let order = Number.POSITIVE_INFINITY;
  if (data.order !== undefined && data.order !== "") {
    order = Number(data.order);
    if (!Number.isFinite(order)) fail(`${filename}: "order" must be a number`);
  }

  const words = countWords(body);
  const readingTime = Math.max(1, Math.ceil(words / WORDS_PER_MINUTE));

  return {
    filename,
    slug,
    title: data.title,
    description: data.description,
    category: data.category,
    order,
    date,
    dateObj,
    dateISO: dateObj.toISOString(),
    dateDisplay: dateFormatter.format(dateObj),
    rssDate: dateObj.toUTCString(),
    modifiedDate,
    modifiedISO: modifiedObj.toISOString(),
    readingTime,
    ledeHtml: renderInline(lede),
    bodyHtml: renderMarkdown(body),
    url: `/posts/${slug}.html`,
    absUrl: absoluteUrl(`/posts/${slug}.html`),
  };
}

function loadPosts() {
  if (!existsSync(POSTS_DIR)) fail(`posts directory not found: ${POSTS_DIR}`);
  const files = readdirSync(POSTS_DIR)
    .filter((name) => name.toLowerCase().endsWith(".md"))
    .sort();

  const posts = [];
  const seen = new Map();
  for (const filename of files) {
    const post = normalizePost(filename, readFileSync(join(POSTS_DIR, filename), "utf8"));
    if (!post) continue;
    if (seen.has(post.slug)) {
      fail(`duplicate slug "${post.slug}" in ${seen.get(post.slug)} and ${filename}`);
    }
    seen.set(post.slug, filename);
    posts.push(post);
  }

  posts.sort(
    (a, b) =>
      b.dateObj - a.dateObj ||
      a.order - b.order ||
      a.title.localeCompare(b.title, "en")
  );
  return posts;
}

function listFiles(dir) {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const fullPath = join(dir, entry.name);
    return entry.isDirectory() ? listFiles(fullPath) : [fullPath];
  });
}

function isFile(path) {
  return existsSync(path) && statSync(path).isFile();
}

/** Catch broken internal links/assets before they ever reach production. */
function validateDist() {
  const problems = [];
  const files = listFiles(DIST_DIR);

  for (const file of files.filter((path) => path.endsWith(".html"))) {
    const html = readFileSync(file, "utf8");
    for (const match of html.matchAll(/(?:href|src)="([^"]+)"/g)) {
      const ref = match[1];
      if (!ref || /^(https?:|mailto:|tel:|data:|#)/i.test(ref)) continue;
      const clean = ref.split("#")[0].split("?")[0];
      if (!clean) continue;
      const target = clean.startsWith("/") ? join(DIST_DIR, clean) : join(dirname(file), clean);
      const resolved = clean.endsWith("/") ? join(target, "index.html") : target;
      if (!isFile(resolved)) {
        problems.push(`${relative(DIST_DIR, file)} -> missing ${ref}`);
      }
    }
  }

  const cssFile = join(DIST_DIR, "styles.css");
  const css = readFileSync(cssFile, "utf8");
  for (const match of css.matchAll(/url\(["']?([^"')]+)["']?\)/g)) {
    const ref = match[1].trim();
    if (!ref || /^(data:|https?:)/i.test(ref)) continue;
    const clean = ref.split("#")[0].split("?")[0];
    const target = clean.startsWith("/") ? join(DIST_DIR, clean) : join(dirname(cssFile), clean);
    if (!isFile(target)) problems.push(`styles.css -> missing ${ref}`);
  }

  if (problems.length) {
    fail(`broken local references:\n  ${problems.join("\n  ")}`);
  }
  return files.length;
}

function build() {
  const startedAt = performance.now();
  const posts = loadPosts();
  if (posts.length === 0) fail("no posts found in content/posts/ (all drafts?)");

  rmSync(DIST_DIR, { recursive: true, force: true });
  mkdirSync(DIST_DIR, { recursive: true });
  cpSync(STATIC_DIR, DIST_DIR, { recursive: true });

  const cssHref = `/styles.css?v=${createHash("sha256")
    .update(readFileSync(join(STATIC_DIR, "styles.css")))
    .digest("hex")
    .slice(0, 10)}`;

  writeFileSync(join(DIST_DIR, "index.html"), renderHomePage({ posts, cssHref }));
  mkdirSync(join(DIST_DIR, "posts"), { recursive: true });
  for (const post of posts) {
    writeFileSync(join(DIST_DIR, "posts", `${post.slug}.html`), renderPostPage(post, { cssHref }));
  }
  writeFileSync(join(DIST_DIR, "404.html"), renderNotFoundPage({ cssHref }));
  writeFileSync(join(DIST_DIR, "rss.xml"), renderRss(posts));
  writeFileSync(join(DIST_DIR, "sitemap.xml"), renderSitemap(posts));
  writeFileSync(join(DIST_DIR, "robots.txt"), renderRobots());

  const fileCount = validateDist();
  const elapsed = Math.round(performance.now() - startedAt);

  console.log(`Built ${SITE.name}`);
  for (const post of posts) {
    console.log(`  ${post.date}  ${post.url}  (${post.readingTime} min read)`);
  }
  console.log(`  Pages: index.html, 404.html, ${posts.length} post page(s)`);
  console.log(`  Feeds: rss.xml, sitemap.xml, robots.txt`);
  console.log(`  Assets: ${cssHref}`);
  console.log(`  Output: dist/ (${fileCount} files, validated in ${elapsed} ms)`);
}

try {
  build();
} catch (error) {
  console.error(`\nBlog build failed: ${error.message}\n`);
  process.exitCode = 1;
}
