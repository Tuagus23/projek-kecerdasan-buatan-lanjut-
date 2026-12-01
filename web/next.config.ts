import type { NextConfig } from "next";
const config: NextConfig = {
  poweredByHeader: false,
  async headers() {
    return [
      {
        source: "/",
        headers: [
          {
            key: "Link",
            value: '</index.md>; rel="alternate"; type="text/markdown"',
          },
        ],
      },
    ];
  },
};
export default config;
