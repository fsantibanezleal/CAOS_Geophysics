import { defineConfig } from "@playwright/test";
import { resolve } from "node:path";

const output = process.env.CAOS_PLAYBACK_QA_DIR;
if (!output) throw new Error("Set CAOS_PLAYBACK_QA_DIR to an E-drive temporary directory");
export default defineConfig({
  testDir: "./e2e", testMatch: "recorded-playback-lifecycle.spec.ts", workers: 1,
  timeout: 90_000, outputDir: resolve(output, "results"), reporter: "list",
  use: { baseURL: "http://127.0.0.1:18995", trace: "off" },
  webServer: { command: "node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 18995 --strictPort",
    url: "http://127.0.0.1:18995", reuseExistingServer: false, timeout: 60_000 },
});
