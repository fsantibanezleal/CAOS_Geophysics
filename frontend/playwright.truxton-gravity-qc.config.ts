import { defineConfig } from "@playwright/test";
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, isAbsolute, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = process.env.CAOS_TRUXTON_QA_ROOT;
const rel = root ? relative("E:/_Temp", root) : "..";
if (!root || !isAbsolute(root) || rel.startsWith("..") || isAbsolute(rel)) {
  throw new Error("Set CAOS_TRUXTON_QA_ROOT to an absolute directory under E:/_Temp.");
}

// Stage the same pinned product asset that the production copy hook publishes.
const frontend = dirname(fileURLToPath(import.meta.url));
const asset = readFileSync(resolve(frontend, "..", "data/derived/field/truxton/browser.json"));
if (asset.length !== 55540 || createHash("sha256").update(asset).digest("hex") !==
    "1483dcf20c5a972913d4d5c225e43b0ddea853ee7cd94588dc16e0775b0036b9")
  throw new Error("Truxton QA asset identity mismatch.");
const target = resolve(root, "public/data/field/truxton/browser.json");
mkdirSync(dirname(target), { recursive: true });
writeFileSync(target, asset);

export default defineConfig({
  testDir: "./e2e", testMatch: "truxton-gravity-qc.spec.ts", workers: 1,
  timeout: 60_000, expect: { timeout: 15_000 }, outputDir: resolve(root, "results"), reporter: "list",
  use: { baseURL: "http://127.0.0.1:8919", viewport: { width: 1440, height: 900 },
    launchOptions: process.env.GEOPHYSICS_CHROMIUM_EXECUTABLE ? { executablePath: process.env.GEOPHYSICS_CHROMIUM_EXECUTABLE } : undefined },
  webServer: {
    command: "node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 8919 --strictPort",
    cwd: frontend,
    url: "http://127.0.0.1:8919", reuseExistingServer: false, timeout: 60_000,
    env: { CAOS_VITE_PUBLIC_DIR: resolve(root, "public"), CAOS_VITE_CACHE_DIR: resolve(root, "vite-cache") },
  },
});
