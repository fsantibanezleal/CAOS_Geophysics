import { defineConfig } from "@playwright/test";
import { resolve } from "node:path";

export default defineConfig({
  testDir: "./e2e",
  testMatch: "phase-picker-live.spec.ts",
  workers: 1,
  timeout: 120_000,
  expect: { timeout: 30_000 },
  outputDir: process.env.CAOS_PHASE_QA_DIR ? resolve(process.env.CAOS_PHASE_QA_DIR, "test-results") : "./node_modules/.phase-picker-qa/test-results",
  reporter: [["list"], ["json", { outputFile: process.env.CAOS_PHASE_QA_DIR ? resolve(process.env.CAOS_PHASE_QA_DIR, "report.json") : "./node_modules/.phase-picker-qa/report.json" }]],
  use: { baseURL: "http://127.0.0.1:8899", viewport: { width: 1440, height: 1000 }, trace: "retain-on-failure",
    launchOptions: process.env.GEOPHYSICS_CHROMIUM_EXECUTABLE ? { executablePath: process.env.GEOPHYSICS_CHROMIUM_EXECUTABLE } : undefined },
  webServer: {
    command: "npm run preview -- --host 127.0.0.1 --port 8899 --strictPort",
    cwd: resolve("."),
    url: "http://127.0.0.1:8899/",
    // CI owns its isolated preview server. Local diagnostics can opt into a
    // separately managed server so the preview survives runner teardown.
    reuseExistingServer: process.env.CAOS_PLAYWRIGHT_REUSE_SERVER === "1",
    timeout: 60_000,
  },
});
