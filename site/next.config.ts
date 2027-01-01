import type { NextConfig } from "next";

// Set SITE_BASE_PATH=/some-folder to serve the site from a folder of a domain. Default: the root.
const basePath = process.env.SITE_BASE_PATH ?? "";

const config: NextConfig = {
  output: "export",
  trailingSlash: true,
  basePath,
  env: { SITE_BASE_PATH: basePath },
};

export default config;
