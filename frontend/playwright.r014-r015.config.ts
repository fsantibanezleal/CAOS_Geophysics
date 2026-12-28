import { defineConfig } from "@playwright/test";
import { dirname, isAbsolute, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const frontend = dirname(fileURLToPath(import.meta.url));
const output = process.env.GEOPHYSICS_R014_R015_OUTPUT;
const relativeOutput = output ? relative("E:/_Temp", output) : "..";
if (!output || !isAbsolute(output) || relativeOutput.startsWith("..") || isAbsolute(relativeOutput))
  throw new Error("Set GEOPHYSICS_R014_R015_OUTPUT to an absolute directory under E:/_Temp.");

export default defineConfig({
  testDir: "./e2e",
  testMatch: ["scientific-views.spec.ts", "animation-controls.spec.ts", "visual-matrix.spec.ts"],
  workers: 2,
  timeout: 120_000,
  expect: { timeout: 20_000 },
  outputDir: resolve(output, "results"),
  reporter: [["list"], ["json", { outputFile: resolve(output, "report.json") }]],
  use: {
    baseURL: "http://127.0.0.1:18998", trace: "off",
    launchOptions: process.env.GEOPHYSICS_CHROMIUM_EXECUTABLE ? { executablePath: process.env.GEOPHYSICS_CHROMIUM_EXECUTABLE } : undefined,
  },
  webServer: {
    command: "node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 18998 --strictPort",
    cwd: frontend, url: "http://127.0.0.1:18998/", reuseExistingServer: false, timeout: 60_000,
  },
});
