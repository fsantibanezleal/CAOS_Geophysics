import { defineConfig } from "@playwright/test";
import base from "./playwright.mt-local.config";

export default defineConfig({ ...base, testMatch: ["mt-collection.spec.ts"] });
