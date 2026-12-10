import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Hide the dev-only badge while comparing the experimental layouts.
  devIndicators: false,
  // The browser tests run their own copy of the site, kept apart from the usual one.
  distDir: process.env.NEXT_DIST_DIR ?? ".next",
  // The browser calls /api on this site; Next.js passes it on to the backend.
  async rewrites() {
    const backend = process.env.BACKEND_URL ?? "http://localhost:8000";
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },
};

export default nextConfig;
