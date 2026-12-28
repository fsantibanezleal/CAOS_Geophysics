import { defineConfig } from "@playwright/test";
import base from "./playwright.magnetic-correction.config";
export default defineConfig(base,{testMatch:"amargosa-provider.spec.ts"});
