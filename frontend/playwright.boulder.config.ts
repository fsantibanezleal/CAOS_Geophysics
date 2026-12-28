import { defineConfig } from "@playwright/test";
import { isAbsolute, resolve } from "node:path";
import base from "./playwright.magnetic-result.config";

const output = process.env.BOULDER_QA_OUTPUT;
if (!output || !isAbsolute(output)) throw new Error("Set BOULDER_QA_OUTPUT to an external absolute path.");
export default defineConfig({ ...base, testMatch: "boulder-uas.spec.ts",
  outputDir: resolve(output, "results"), reporter: "list" });
