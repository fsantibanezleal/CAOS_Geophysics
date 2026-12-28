import { expect, test } from "@playwright/test";
import { spawn, type ChildProcess } from "node:child_process";
import { createHash } from "node:crypto";
import { fileURLToPath } from "node:url";

const frontend = fileURLToPath(new URL("../", import.meta.url));
const origin = "http://127.0.0.1:4341";
let server: ChildProcess;

test.use({ baseURL: origin, channel: "msedge" });
test.beforeAll(async () => {
  server = spawn(process.execPath, ["node_modules/vite/bin/vite.js", "--host", "127.0.0.1", "--port", "4341", "--strictPort"],
    { cwd: frontend, stdio: "ignore", windowsHide: true });
  for (let i = 0; i < 120; i++) {
    if (server.exitCode !== null) throw new Error("EDI panel test server exited.");
    try { if ((await fetch(origin)).ok) return; } catch { /* wait for Vite */ }
    await new Promise(resolve => setTimeout(resolve, 500));
  }
  throw new Error("EDI panel test server did not start.");
});
test.afterAll(() => { server?.kill(); });

test("preliminary inverse displays intervals and rejects a mismatched file hash", async ({ page }) => {
  // Exercise the browser interface with a deterministic worker response.
  await page.addInitScript(() => {
    class FixtureWorker {
      onmessage: ((event: MessageEvent) => void) | null = null;
      onerror: ((event: ErrorEvent) => void) | null = null;
      terminate() {}
      postMessage(data: { bytes: ArrayBuffer; parameters?: { initial_ohm_m: number[]; bootstrap_samples: number } }) {
        void (async () => {
          const digest = await crypto.subtle.digest("SHA-256", data.bytes);
          const hash = Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, "0")).join("");
          const f = Array.from({ length: 12 }, (_, i) => i + 1);
          const tensor = (a: number, b: number) => f.map(() => [[0, a], [b, 0]]);
          const curve = { apparent: f.map(() => 100), phase: f.map(() => 45) };
          const compatibility = { xx_component_wrms: 0, yy_component_wrms: 0,
            antisymmetry_conservative_wrms: 0, threshold: 3, passes_screen: true };
          const screen = { schema: "caos/edi-preflight-preview/v1", id: "control", frequencies_hz: f,
            tensor: { real: tensor(1, -1), imag: tensor(1, -1), sigma: f.map(() => [[1, 1], [1, 1]]),
              rotation_deg: f.map(() => 0) }, compatibility, one_d_inversion_eligible: false,
            provenance: { source_sha256: hash, source_bytes: data.bytes.byteLength, official_parser_verified: false },
            observed: { xy: curve, yx: curve } };
          const wrong = document.documentElement.dataset.badInverseHash === "true";
          const parameters = data.parameters;
          const result = parameters ? {
            schema: "caos/edi-preliminary-inverse/v1", official_parser_verified: false, truth: null,
            screen: { ...screen, provenance: { ...screen.provenance, source_sha256: wrong ? "b".repeat(64) : hash } },
            parameters, browser_execution: { original_sha256: hash },
            inverse: { model: parameters.initial_ohm_m, predicted: curve,
              metrics: { active_component_wrms: 1, withheld_component_wrms: 2 },
              solver: { success: true, stop_reason: "converged" }, identifiability: { status: "unresolved" },
              uncertainty: { status: "computed", requested: parameters.bootstrap_samples,
                completed: parameters.bootstrap_samples, confidence: 0.95,
                lower: parameters.initial_ohm_m.map(() => 90), upper: parameters.initial_ohm_m.map(() => 110) } },
            evaluation_protocol: { training_mask: f.map((_, i) => i % 5 !== 4),
              other_component_check: { training_wrms: 1.5, withheld_wrms: 2.5, used_for_selection: false } },
          } : screen;
          this.onmessage?.(new MessageEvent("message", { data: { ok: true, result } }));
        })();
      }
    }
    window.Worker = FixtureWorker as unknown as typeof Worker;
  });
  const bytes = Buffer.alloc(128, 65);
  const hash = createHash("sha256").update(bytes).digest("hex");
  await page.goto("/app?instrument=mt-local");
  await page.getByLabel("EDI sounding file").setInputFiles({ name: "control.edi", mimeType: "text/plain", buffer: bytes });
  await page.getByLabel("Input impedance units").selectOption("mt");
  await page.getByLabel("Time sign convention").selectOption("+");
  await page.getByLabel("Variance convention").selectOption("complex");
  await page.getByLabel("Rotation handling").selectOption("preserve");
  await page.getByRole("button", { name: "Run preliminary tensor screen" }).click();
  await expect(page.getByText("Preliminary screen passed", { exact: true })).toBeVisible();
  await page.getByLabel("Layer model").selectOption("1");
  await page.getByLabel(/Initial resistivity, layer 1/).fill("80");
  const run = page.getByRole("button", { name: "Run exploratory inversion" });
  await run.click();
  await expect(page.getByText("Conditional lower [Ω m]")).toBeVisible();
  await expect(page.getByText("Conditional upper [Ω m]")).toBeVisible();
  const pending = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export preliminary result" }).click();
  const stream = await (await pending).createReadStream();
  const chunks: Buffer[] = [];
  for await (const chunk of stream) chunks.push(Buffer.from(chunk));
  const receipt = JSON.parse(Buffer.concat(chunks).toString());
  expect(receipt.screen.provenance.source_sha256).toBe(hash);
  expect(receipt.parameters).toEqual({ thickness_m: [], initial_ohm_m: [80], beta: 0.05, bootstrap_samples: 20, seed: 61001 });
  await page.evaluate(() => { document.documentElement.dataset.badInverseHash = "true"; });
  await run.click();
  await expect(page.getByRole("alert")).toContainText("Invalid preliminary inverse result");
  await expect(page.getByRole("button", { name: "Export preliminary result" })).toHaveCount(0);
});
