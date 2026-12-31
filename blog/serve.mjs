#!/usr/bin/env node
// Minimal local preview server for the built blog (dist/).
// Mirrors the production nginx behaviour: clean 404 page, security headers,
// no-cache HTML, long-lived static assets.
//
//   node serve.mjs [port]      (default: 4173, or PORT env var)

import { createReadStream, existsSync, statSync } from "node:fs";
import { createServer } from "node:http";
import { dirname, extname, join, normalize, sep } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "dist");
const PORT = Number(process.argv[2] || process.env.PORT || 4173);
const HOST = process.env.HOST || "127.0.0.1";

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".xml": "application/xml; charset=utf-8",
  ".txt": "text/plain; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".ico": "image/x-icon",
  ".woff2": "font/woff2",
};

const SECURITY_HEADERS = {
  "X-Content-Type-Options": "nosniff",
  "X-Frame-Options": "DENY",
  "Referrer-Policy": "strict-origin-when-cross-origin",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
  "Content-Security-Policy":
    "default-src 'self'; img-src 'self' data:; style-src 'self'; font-src 'self'; script-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
};

function resolveRequestPath(requestUrl) {
  let pathname;
  try {
    pathname = decodeURIComponent(new URL(requestUrl, "http://localhost").pathname);
  } catch {
    return null;
  }
  if (pathname.includes("\0")) return null;
  const candidate = normalize(join(ROOT, pathname));
  if (candidate !== ROOT && !candidate.startsWith(ROOT + sep)) return null;
  if (existsSync(candidate) && statSync(candidate).isDirectory()) {
    const index = join(candidate, "index.html");
    return existsSync(index) ? index : null;
  }
  return candidate;
}

if (!existsSync(join(ROOT, "index.html"))) {
  console.error("No build found in dist/. Run `node build.mjs` first (or `npm run preview`).");
  process.exit(1);
}

const server = createServer((request, response) => {
  if (request.method !== "GET" && request.method !== "HEAD") {
    response.writeHead(405, {
      "Content-Type": "text/plain; charset=utf-8",
      Allow: "GET, HEAD",
      ...SECURITY_HEADERS,
    });
    response.end("Method Not Allowed");
    return;
  }

  const target = resolveRequestPath(request.url || "/");
  let file = target && existsSync(target) && statSync(target).isFile() ? target : null;
  let status = 200;

  if (!file) {
    status = 404;
    file = join(ROOT, "404.html");
    if (!existsSync(file)) {
      response.writeHead(404, { "Content-Type": "text/plain; charset=utf-8", ...SECURITY_HEADERS });
      response.end("Not Found");
      return;
    }
  }

  const ext = extname(file).toLowerCase();
  let contentType = MIME[ext] || "application/octet-stream";
  if (file.endsWith("rss.xml")) contentType = "application/rss+xml; charset=utf-8";

  const headers = {
    "Content-Type": contentType,
    "Content-Length": statSync(file).size,
    ...SECURITY_HEADERS,
  };
  if (status === 404) headers["Cache-Control"] = "no-store";
  else if (ext === ".html" || ext === ".xml" || ext === ".txt") headers["Cache-Control"] = "no-cache";
  else headers["Cache-Control"] = "public, max-age=2592000";

  response.writeHead(status, headers);
  if (request.method === "HEAD") {
    response.end();
    return;
  }
  createReadStream(file).pipe(response);
});

server.listen(PORT, HOST, () => {
  console.log(`FraudSense Labs Blog preview: http://localhost:${PORT}`);
});
