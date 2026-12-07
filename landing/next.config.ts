import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Static export: `next build` writes a plain site to ./out (Vercel serves it as-is).
  output: "export",
  images: { unoptimized: true },
  // Django's URLs end in "/". Without this, Vercel strips the slash before the rewrites to
  // Django run, and Django adds it back: an endless redirect on /api/v1/live/ and friends.
  trailingSlash: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
