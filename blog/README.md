# FraudSense Labs Blog

Static blog for [blog.fraudsenselabs.com](https://blog.fraudsenselabs.com), built with a
zero-dependency Node script. Posts are Markdown files; `node build.mjs` renders them into a
plain static site in `dist/`, which is served by nginx in production.

## Publishing a post

1. Create a Markdown file in `content/posts/`, e.g. `content/posts/my-new-post.md`.
2. Add the front matter block at the top:

   ```markdown
   ---
   title: "Post title"
   description: "One-sentence summary used for meta tags, cards and RSS."
   lede: "Optional larger intro paragraph shown under the title."   # optional, defaults to description
   date: 2026-09-01              # YYYY-MM-DD, required
   updated: 2026-09-04           # optional, defaults to date
   category: Advisory            # required, shown as the card tag
   order: 4                      # optional, tie-breaker for posts on the same date
   draft: true                   # optional, set true to keep a post out of the build
   ---
   ```

3. Write the body in Markdown: `##`/`###` headings, paragraphs, lists, blockquotes (`>` renders as a
   highlighted callout), fenced code blocks, links, **bold**, *italic*, and `` `inline code` ``.
   Raw HTML is escaped on purpose.
4. Run `npm run preview` in `blog/` and check the result at <http://localhost:4173>.
5. Commit and push. The site is ordered newest first (then by `order`, then title).

The URL is `/posts/<filename>.html` (or the `slug` front matter field if you set one). Existing
post URLs are kept as-is, so old links do not break.

## Commands

Run from `blog/` (Node 20+; no `npm install` needed):

| Command | What it does |
| --- | --- |
| `node build.mjs` / `npm run build` | Builds the full site into `dist/` and checks every local link and asset reference. Fails the build on broken references, bad front matter, duplicate slugs or empty bodies. |
| `npm run preview` | Builds, then serves `dist/` at <http://localhost:4173> with the same 404 page, security headers and cache rules as production. |

## Project layout

```
blog/
  content/posts/*.md   Markdown posts (the only files you normally edit)
  static/              Copied verbatim to dist/: styles.css, fonts, favicon, OG image, icons
  lib/site.mjs         Site-wide constants (name, URL, nav links, social image)
  lib/markdown.mjs     Dependency-free Markdown renderer
  lib/templates.mjs    HTML page, RSS, sitemap and robots.txt templates
  build.mjs            Reads posts, renders pages, writes and validates dist/
  serve.mjs            Local preview server
  Dockerfile           Multi-stage build: Node builds the site, nginx serves it
  nginx.conf           Compression, security headers, cache rules, custom 404
```

Generated per build: `index.html`, `posts/<slug>.html`, `404.html`, `rss.xml`, `sitemap.xml`,
`robots.txt`. CSS is cache-busted automatically with a content hash (`/styles.css?v=…`), so
there is no manual `?v=` query string to bump when editing styles.

## Site-wide settings

- **Brand, links, nav and social copy:** `lib/site.mjs`
- **Styling:** `static/styles.css`
- **Social share image (1200×630):** `static/og-image.png`
- **Favicon / touch icon:** `static/favicon.svg`, `static/apple-touch-icon.png`

## Deployment

The blog ships as its own container defined in the root `docker-compose.prod.yml` (`blog` service,
built from `./blog`). Caddy routes `blog.fraudsenselabs.com` to it. To deploy on the VPS:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml up -d --build blog caddy
```

`Dockerfile` builds the site in a `node:22-alpine` stage and copies `dist/` into `nginx:alpine`,
so the server never needs source files or Node installed. `.github/workflows/blog.yml` builds the
site and the Docker image on every push/PR touching `blog/`.
