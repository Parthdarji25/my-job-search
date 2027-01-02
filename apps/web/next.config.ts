import type { NextConfig } from "next";

const api = process.env.API_ORIGIN ?? "http://127.0.0.1:8100";
const development = process.env.NODE_ENV === "development";

// region: csp
const csp = [
  "default-src 'self'",
  // Next.js needs inline scripts to start the page; development also needs eval for live reload.
  `script-src 'self' 'unsafe-inline'${development ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data:",
  "font-src 'self'",
  "connect-src 'self'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");
// endregion: csp

const config: NextConfig = {
  poweredByHeader: false,
  // They turn a place in a crash report into a line of our source, which is public anyway. Browsers load them only
  // when the developer tools are open.
  productionBrowserSourceMaps: true,
  // Only the local browser-test build sets this. CI and deployments always check types.
  typescript: { ignoreBuildErrors: process.env.SKIP_BUILD_TYPES === "1" },
  // The browser only talks to this site, so the session cookie is first-party. The calendar feed has its own route,
  // because a failed rewrite logs the full address and that address is a secret.
  rewrites: async () => [{ source: "/api/:path((?!calendar/).*)", destination: `${api}/api/:path` }],
  headers: async () => [
    // A new version must be noticed at once.
    { source: "/sw.js", headers: [{ key: "Cache-Control", value: "no-cache" }] },
    {
      source: "/((?!api/).*)",
      headers: [
        { key: "Content-Security-Policy", value: csp },
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
      ],
    },
  ],
};

export default config;
