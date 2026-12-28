import { defineConfig } from "@playwright/test";
import { resolve } from "node:path";

const output = process.env.CAOS_JOINT_QA_DIR;
if (!output) throw new Error("Set CAOS_JOINT_QA_DIR to an E-drive temporary directory");
export default defineConfig({
  testDir: "./e2e", testMatch: "joint-workflow.spec.ts", workers: 1, timeout: 30_000,
  outputDir: resolve(output, "results"), reporter: "list", use: { baseURL: "http://127.0.0.1:18996", trace: "off" },
  webServer: { command: "node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 18996 --strictPort",
    url: "http://127.0.0.1:18996", reuseExistingServer: false, timeout: 60_000 },
});
