import { defineConfig } from "@playwright/test";
import { isAbsolute, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const frontend = fileURLToPath(new URL(".", import.meta.url));
const output = process.env.GEOPHYSICS_R012_R013_OUTPUT;
const fromTemp = output ? relative("E:/_Temp", output) : "..";
if (!output || !isAbsolute(output) || fromTemp.startsWith("..") || isAbsolute(fromTemp)) {
  throw new Error("Set GEOPHYSICS_R012_R013_OUTPUT to an absolute directory under E:/_Temp.");
}
const destination = resolve(output);
export default defineConfig({
  testDir: "./e2e",
  testMatch: ["routes-shell.spec.ts", "selected-case-reactivity.spec.ts", "project-navigation.spec.ts"],
  workers: 1,
  timeout: 90_000,
  outputDir: resolve(destination, "results"),
  reporter: [["list"], ["json", { outputFile: resolve(destination, "report.json") }]],
  use: { baseURL: "http://127.0.0.1:18997", viewport: { width: 1440, height: 900 }, trace: "off",
    launchOptions: process.env.GEOPHYSICS_CHROMIUM_EXECUTABLE ? { executablePath: process.env.GEOPHYSICS_CHROMIUM_EXECUTABLE } : undefined },
  webServer: {
    command: "node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 18997 --strictPort",
    cwd: frontend, url: "http://127.0.0.1:18997/", reuseExistingServer: false, timeout: 60_000,
  },
});
