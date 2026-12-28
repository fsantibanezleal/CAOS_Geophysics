import { defineConfig } from "@playwright/test";
import { courseQaPaths } from "./e2e/m01-course-output";
import { fileURLToPath } from "node:url";
const output=courseQaPaths(process.env.MAGNETIC_RESULT_QA_OUTPUT,"magnetic-correction",
  fileURLToPath(new URL("../",import.meta.url)),"MAGNETIC_RESULT_QA_OUTPUT");
export default defineConfig({
  testDir:"./e2e",testMatch:"magnetic-correction.spec.ts",workers:1,timeout:90000,
  outputDir:output.results,reporter:[["list"]],
  use:{baseURL:"http://127.0.0.1:4338",channel:"msedge",trace:"retain-on-failure"},
  webServer:{command:"node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 4338 --strictPort",
    url:"http://127.0.0.1:4338",reuseExistingServer:false,timeout:60000},
});
