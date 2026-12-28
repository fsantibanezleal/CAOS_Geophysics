import { defineConfig } from "@playwright/test";
import { isAbsolute, relative, resolve } from "node:path";

const root = process.env.CAOS_SEGY_QA_ROOT;
const rel = root ? relative("E:/_Temp", root) : "..";
if (!root || !isAbsolute(root) || rel.startsWith("..") || isAbsolute(rel))
  throw new Error("Set CAOS_SEGY_QA_ROOT to an absolute directory under E:/_Temp.");

export default defineConfig({
  testDir: "./e2e", testMatch: "segy-qc.spec.ts", workers: 1, timeout: 60_000,
  outputDir: resolve(root, "results"), reporter: "list",
  use: { baseURL: "http://127.0.0.1:8921", viewport: { width: 1440, height: 900 } },
  webServer: { command: "node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 8921 --strictPort",
    url: "http://127.0.0.1:8921", reuseExistingServer: false, timeout: 60_000,
    env: { CAOS_VITE_PUBLIC_DIR: resolve(root, "public"), CAOS_VITE_CACHE_DIR: resolve(root, "vite-cache") } },
});
