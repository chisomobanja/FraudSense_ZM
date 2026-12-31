// Site-wide constants for the FraudSense Labs blog.
// Edit these once; every generated page, feed and sitemap reads from here.

export const SITE = {
  name: "FraudSense Labs Blog",
  shortName: "FraudSense Labs",
  tagline: "Threat research for African mobile money ecosystems.",
  description:
    "Threat research, fraud technique analysis, and mobile money scam advisories from FraudSense Labs.",
  url: "https://blog.fraudsenselabs.com",
  locale: "en",
  author: "FraudSense Labs",
  topics: ["Mobile Money Fraud", "Fraud Intelligence", "Scam Advisories", "FZ-TXXX"],
  links: {
    main: "https://fraudsenselabs.com",
    research: "https://fraudsenselabs.com/research",
    lookup: "https://fraudsenselabs.com/community/lookup",
    contact: "mailto:hello@fraudsenselabs.com",
    contactLabel: "hello@fraudsenselabs.com",
    rss: "/rss.xml",
  },
  ogImage: "/og-image.png",
  ogImageWidth: 1200,
  ogImageHeight: 630,
  ogImageAlt: "FraudSense Labs — Threat research & fraud advisories",
  homeTitle: "FraudSense Labs Blog — Mobile money fraud research & advisories",
  homeHeading: "Threat research & fraud advisories",
  homeIntro:
    "Field notes on mobile money fraud, detection engineering, and scam patterns across African financial ecosystems.",
};

/** Turn a root-relative path ("/posts/foo.html") into an absolute URL. */
export function absoluteUrl(pathname) {
  if (/^https?:\/\//i.test(pathname)) return pathname;
  return new URL(pathname, `${SITE.url}/`).href;
}
