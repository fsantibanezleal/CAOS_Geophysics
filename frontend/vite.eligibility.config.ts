import { defineConfig } from "vite";
import base from "./vite.config";

// The local API harness serves public files directly. Avoid copying the 1 GiB data tree.
export default defineConfig({ ...base, build: { ...base.build, copyPublicDir: false } });
