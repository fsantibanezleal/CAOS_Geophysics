import { defineConfig } from "@playwright/test";
import base from "./playwright.magnetic-result.config";

export default defineConfig(base, { testMatch: "madoi-magnetic.spec.ts" });
