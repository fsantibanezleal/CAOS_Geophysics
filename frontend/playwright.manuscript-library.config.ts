import { defineConfig } from "@playwright/test";
import base from "./playwright.r012-r013.config";
export default defineConfig({ ...base, testMatch: "manuscript-library.spec.ts" });
