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

const nextConfig: NextConfig = {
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
