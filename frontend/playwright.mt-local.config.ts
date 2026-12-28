import { defineConfig } from "@playwright/test";
import { isAbsolute, resolve } from "node:path";

const outputDir = process.env.GEOPHYSICS_MT_LOCAL_QA_OUTPUT;
if (!outputDir || !isAbsolute(outputDir)) throw new Error("Set an absolute external QA output directory.");
const resolved = resolve(outputDir);
if (!/^[Ee]:[\\/]/.test(resolved)) throw new Error("MT local QA output must be on E:.");
export default defineConfig({
  testDir: "./e2e", testMatch: ["mt-local.spec.ts", "mt-inverse-panel.spec.ts"],
  workers: 1, timeout: 240000, outputDir: resolved, reporter: "list",
});
