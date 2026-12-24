import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // No Cache Components: every page is made at build time. With them, an unknown lesson answers 200, and the text of a
  // lesson stays hidden without JavaScript.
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
