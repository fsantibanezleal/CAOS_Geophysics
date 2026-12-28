import { expect, test } from "@playwright/test";
import { spawn, type ChildProcess } from "node:child_process";
import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";

const frontend = fileURLToPath(new URL("../", import.meta.url));
const fixture = fileURLToPath(new URL("../../data/fixtures/edi/halfspace-100-native.edi", import.meta.url));
const origin = "http://127.0.0.1:4340";
let server: ChildProcess;
test.use({ baseURL: origin, channel: "msedge" });

test.beforeAll(async () => {
  server = spawn(process.execPath, ["node_modules/vite/bin/vite.js", "--host", "127.0.0.1", "--port", "4340", "--strictPort"],
    { cwd: frontend, stdio: "ignore", windowsHide: true });
  for (let i = 0; i < 120; i++) {
    if (server.exitCode !== null) throw new Error("EDI test server exited before becoming ready.");
    try { if ((await fetch(origin)).ok) return; } catch { /* wait for Vite */ }
    await new Promise(resolve => setTimeout(resolve, 500));
  }
  throw new Error("EDI test server did not start.");
});
test.afterAll(() => { server?.kill(); });

test("local EDI screen exports canonical compatibility and surfaces worker errors", async ({ page }) => {
  test.setTimeout(360000);
  await page.goto("/app?instrument=mt-local");
  const run = page.getByRole("button", { name: "Run preliminary tensor screen" });
  await expect(run).toBeDisabled();
  await page.getByLabel("EDI sounding file").setInputFiles(fixture);
  await page.getByLabel("Input impedance units").selectOption("mt");
  await page.getByLabel("Time sign convention").selectOption("+");
  await page.getByLabel("Variance convention").selectOption("complex");
  await page.getByLabel("Rotation handling").selectOption("preserve");
  await run.click();
  await expect(page.getByText("Preliminary screen passed", { exact: true })).toBeVisible({ timeout: 185000 });
  await page.getByLabel("Response view").selectOption("phase");
  await page.getByLabel("Frequency [Hz]").selectOption({ index: 1 });
  const pending = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export preliminary screen receipt" }).click();
  const stream = await (await pending).createReadStream();
  const chunks: Buffer[] = [];
  for await (const chunk of stream) chunks.push(Buffer.from(chunk));
  const receipt = JSON.parse(Buffer.concat(chunks).toString());
  expect(receipt.input.sha256).toBe(createHash("sha256").update(await readFile(fixture)).digest("hex"));
  expect(receipt.preview.provenance.official_parser_verified).toBe(false);
  expect(receipt.compatibility.passes_screen).toBe(true);
  expect(receipt.compatibility.threshold).toBe(3);
  expect(receipt.compatibility.antisymmetry_conservative_wrms).toBeGreaterThanOrEqual(0);
  expect(receipt.one_d_inversion_eligible).toBe(false);
  expect(receipt.inversion_performed).toBe(false);
  expect(receipt.preview.browser_execution.original_sha256).toBe(receipt.input.sha256);
  expect(receipt.preview.browser_execution.source_sha256.edi_preflight).toMatch(/^[a-f0-9]{64}$/);
  expect(receipt.preview.observed.xy.apparent.length).toBeGreaterThan(0);
  await page.getByLabel("Layer model").selectOption("1");
  await page.getByLabel(/Initial resistivity, layer 1/).fill("80");
  await page.getByRole("button", { name: "Run exploratory inversion" }).click();
  await expect.poll(async () => {
    const alert = page.getByRole("alert");
    if (await alert.count()) throw new Error(await alert.innerText());
    return await page.getByText("Exploratory result", { exact: false }).count();
  }, { timeout: 185000 }).toBeGreaterThan(0);
  const inversePending = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export preliminary result" }).click();
  const inverseStream = await (await inversePending).createReadStream();
  const inverseChunks: Buffer[] = [];
  for await (const chunk of inverseStream) inverseChunks.push(Buffer.from(chunk));
  const inverse = JSON.parse(Buffer.concat(inverseChunks).toString());
  expect(inverse.screen.provenance.source_sha256).toBe(receipt.input.sha256);
  expect(inverse.browser_execution.original_sha256).toBe(receipt.input.sha256);
  expect(inverse.official_parser_verified).toBe(false);
  expect(inverse.inverse.model[0]).toBeCloseTo(100, 3);
  await page.getByLabel("EDI sounding file").setInputFiles({ name: "invalid.edi", mimeType: "text/plain", buffer: Buffer.alloc(256, 65) });
  await expect(page.getByText("Preliminary screen passed", { exact: true })).toHaveCount(0);
  await expect(page.getByTestId("mt-local-inverse")).toHaveCount(0);
  await run.click();
  await expect(page.getByRole("alert")).toBeVisible({ timeout: 185000 });
  await expect(page.getByRole("alert")).not.toBeEmpty();
});
