import { defineConfig } from "@playwright/test";
import { isAbsolute, relative, resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const root = process.env.CAOS_MIMIR_QA_ROOT;
const rel = root ? relative("E:/_Temp", root) : "..";
if (!root || !isAbsolute(root) || rel.startsWith("..") || isAbsolute(rel))
  throw new Error("Set CAOS_MIMIR_QA_ROOT to an absolute directory under E:/_Temp.");
const frontend = dirname(fileURLToPath(import.meta.url));
export default defineConfig({
  testDir: "./e2e", testMatch: "mimir-comparison.spec.ts", workers: 1,
  timeout: 60_000, expect: { timeout: 15_000 }, outputDir: resolve(root, "results"), reporter: "list",
  use: { baseURL: "http://127.0.0.1:8920", viewport: { width: 1440, height: 900 } },
  webServer: { command: "node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 8920 --strictPort",
    cwd: frontend, url: "http://127.0.0.1:8920", reuseExistingServer: false, timeout: 60_000,
    env: { CAOS_VITE_CACHE_DIR: resolve(root, "vite-cache") } },
});
