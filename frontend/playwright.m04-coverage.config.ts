import { defineConfig } from "@playwright/test";
import { isAbsolute, relative, resolve } from "node:path";

const root = process.env.MAGNETIC_RESULT_QA_OUTPUT;
const rel = root ? relative("E:/_Temp", root) : "..";
if (!root || !isAbsolute(root) || rel.startsWith("..") || isAbsolute(rel)) throw new Error("Set MAGNETIC_RESULT_QA_OUTPUT under E:/_Temp.");
export default defineConfig({
  testDir: "./e2e", testMatch: "magnetic-survey.spec.ts", workers: 1, timeout: 60_000,
  outputDir: resolve(root, "results"), reporter: "list", use: { baseURL: "http://127.0.0.1:8932", channel: "msedge" },
  webServer: { command: "node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 8932 --strictPort",
    url: "http://127.0.0.1:8932", reuseExistingServer: false, timeout: 60_000,
    env: { CAOS_VITE_CACHE_DIR: resolve(root, "vite-cache") } },
});
