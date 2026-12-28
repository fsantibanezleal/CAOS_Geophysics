import { defineConfig } from "@playwright/test";
import base from "./playwright.magnetic-result.config";

export default defineConfig(base, { testMatch: "ivrea-gravity.spec.ts" });
