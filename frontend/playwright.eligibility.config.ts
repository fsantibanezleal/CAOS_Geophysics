import { defineConfig } from "@playwright/test";
import { resolve, isAbsolute, relative } from "node:path";

const python = process.env.GEOPHYSICS_QA_PYTHON ?? resolve("../.venv-api/Scripts/python.exe");
const output = process.env.GEOPHYSICS_ELIGIBILITY_OUTPUT;
const fromTemp = output ? relative("E:/_Temp", output) : "..";
if (!output || !isAbsolute(output) || fromTemp.startsWith("..") || isAbsolute(fromTemp))
  throw new Error("Set GEOPHYSICS_ELIGIBILITY_OUTPUT to an absolute directory under E:/_Temp.");

export default defineConfig({
  testDir: "./e2e", testMatch: "eligibility.spec.ts", workers: 1,
  timeout: 60_000, expect: { timeout: 15_000 },
  outputDir: resolve(output, "test-results"),
  reporter: [["list"], ["json", { outputFile: resolve(output, "report.json") }]],
  use: { baseURL: "http://127.0.0.1:8877", viewport: { width: 1440, height: 900 }, trace: "retain-on-failure",
    launchOptions: process.env.GEOPHYSICS_CHROMIUM_EXECUTABLE ? { executablePath: process.env.GEOPHYSICS_CHROMIUM_EXECUTABLE } : undefined },
  webServer: {
    command: `"${python}" "${resolve("../tests/ui/processing_devserver.py")}"`,
    cwd: resolve(".."), url: "http://127.0.0.1:8877/__qa/processing",
    reuseExistingServer: false, timeout: 60_000,
    env: { PYTHONPATH: resolve(".."), PYTHONDONTWRITEBYTECODE: "1", GEOPHYSICS_QA_PORT: "8877",
      GEOPHYSICS_QA_ROOT: resolve(output, "api"), GEOPHYSICS_QA_DIST: resolve(output, "build") },
  },
});
