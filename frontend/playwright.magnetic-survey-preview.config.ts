import { defineConfig } from "@playwright/test";
import { fileURLToPath } from "node:url";
import { courseQaPaths } from "./e2e/m01-course-output";

const output = courseQaPaths(process.env.M04_PREVIEW_QA_OUTPUT, "m04-preview",
  fileURLToPath(new URL("../", import.meta.url)), "M04_PREVIEW_QA_OUTPUT");
export default defineConfig({
  testDir: "./e2e", testMatch: "magnetic-survey-preview.spec.ts", workers: 1, timeout: 120000,
  outputDir: output.results, reporter: [["list"]],
  use: { baseURL: "http://127.0.0.1:4339", channel: "msedge" },
  webServer: { command: "node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 4339 --strictPort",
    url: "http://127.0.0.1:4339", reuseExistingServer: false, timeout: 60000 },
});
