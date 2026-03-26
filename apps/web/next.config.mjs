import path from "node:path";
import { fileURLToPath } from "node:url";

const currentDir = path.dirname(fileURLToPath(import.meta.url));

/** @type {import('next').NextConfig} */
const nextConfig = {
  typedRoutes: true,
  outputFileTracingRoot: path.join(currentDir, "..", ".."),
  /** Same-origin `/api/v1/*` is handled by `app/api/v1/[...path]/route.ts` (graceful 503 if backend is down). */
};

export default nextConfig;
