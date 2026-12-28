import { defineConfig } from "@playwright/test";
import { existsSync } from "node:fs";
import { dirname, isAbsolute, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const frontend = dirname(fileURLToPath(import.meta.url));
const root = resolve(frontend, "..");
const evidence = process.env.MAGNETIC_RESULT_QA_OUTPUT;
if (!evidence || !isAbsolute(evidence)) {
  throw new Error("Set MAGNETIC_RESULT_QA_OUTPUT to an absolute path outside every Git checkout.");
}
const output = resolve(evidence);
const fromRoot = relative(root, output);
if (!fromRoot.startsWith("..") && !isAbsolute(fromRoot)) {
  throw new Error("Magnetic-result browser evidence must be outside the product checkout.");
}
for (let parent = output; ; parent = dirname(parent)) {
  if (existsSync(resolve(parent, ".git"))) {
    throw new Error("Magnetic-result browser evidence must be outside every Git checkout.");
  }
  if (parent === dirname(parent)) break;
}

export default defineConfig({
  testDir: "./e2e",
  testMatch: "magnetic-survey.spec.ts",
  workers: 1,
  retries: 0,
  timeout: 90_000,
  expect: { timeout: 15_000 },
  outputDir: resolve(output, "playwright-results"),
  reporter: [["list"], ["json", { outputFile: resolve(output, "playwright-report.json") }]],
  use: {
    baseURL: "http://127.0.0.1:8899",
    viewport: { width: 1440, height: 1000 },
    trace: "retain-on-failure",
  },
  webServer: {
    command: `node node_modules/vite/bin/vite.js preview --host 127.0.0.1 --port 8899 --strictPort${process.env.CAOS_VISUAL_BUILD ? ` --outDir "${process.env.CAOS_VISUAL_BUILD}"` : ""}`,
    cwd: frontend,
    url: "http://127.0.0.1:8899/",
    reuseExistingServer: false,
    timeout: 60_000,
  },
});
