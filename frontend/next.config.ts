import type { NextConfig } from "next";

/** Where the API runs online, such as https://retainiq-api.onrender.com. Not needed on your own computer. */
function apiOrigin() {
  const value = process.env.API_ORIGIN?.trim();
  if (!value) {
    // Without this, a forgotten setting would quietly put the sample data online.
    if (process.env.VERCEL) throw new Error("Set API_ORIGIN to the address of the RetainIQ API, such as https://retainiq-api.onrender.com, then deploy again.");
    return undefined;
  }
  return new URL(value.includes("://") ? value : `https://${value}`).origin;
}

const origin = apiOrigin();

const isDev = process.env.NODE_ENV !== "production";
// On your own computer the website calls the API directly, on another port. Online, it is on the same address.
const apiUrl = origin ? "" : (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000");
const otherAddress = apiUrl.startsWith("http") ? ` ${new URL(apiUrl).origin}` : "";

/**
 * What the pages may load and where they may send data: only this website. If someone ever got a script into a page,
 * it couldn't send customers' data to another server, and no other website can show ours in a frame.
 * Scripts inside the page stay allowed, because Next.js writes its own there and the theme is set before the first paint.
 */
const policy = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self' data:",
  `connect-src 'self'${otherAddress}${isDev ? " ws:" : ""}`,
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

const securityHeaders = [
  { key: "Content-Security-Policy", value: policy },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), payment=()" },
  { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
  // Browsers follow this only on HTTPS, so it changes nothing on localhost.
  { key: "Strict-Transport-Security", value: "max-age=63072000; includeSubDomains" },
];

const nextConfig: NextConfig = {
  poweredByHeader: false,
  // The API sets its own headers.
  headers: async () => [{ source: "/((?!api/v1/).*)", headers: securityHeaders }],
  turbopack: {
    rules: {
      "*.css": { loaders: ["@tailwindcss/turbopack"], as: "*.css" },
    },
  },
  // The browser only talks to the website, which passes API requests on. Browsers would block the login cookie
  // if the website and the API were on two unrelated addresses.
  ...(origin && {
    env: { NEXT_PUBLIC_API_URL: "/api/v1", NEXT_PUBLIC_DATA_SOURCE: "api" },
    rewrites: async () => [{ source: "/api/v1/:path*", destination: `${origin}/api/v1/:path*` }],
  }),
};

export default nextConfig;
