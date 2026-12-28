import { expect, test } from "@playwright/test";
import { spawn, type ChildProcess } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync } from "node:fs";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";

const frontend = fileURLToPath(new URL("../", import.meta.url));
const fixture = new URL("../../data/fixtures/edi/halfspace-100-native.edi", import.meta.url);
const origin = "http://127.0.0.1:4341";
let server: ChildProcess;
test.use({ baseURL: origin, channel: "msedge" });

test.beforeAll(async () => {
  server = spawn(process.execPath, ["node_modules/vite/bin/vite.js", "--host", "127.0.0.1", "--port", "4341", "--strictPort"],
    { cwd: frontend, stdio: "ignore", windowsHide: true });
  for (let i = 0; i < 120; i++) {
    if (server.exitCode !== null) throw new Error("EDI collection server exited.");
    try { if ((await fetch(origin)).ok) return; } catch { /* wait for Vite */ }
    await new Promise(resolve => setTimeout(resolve, 500));
  }
  throw new Error("EDI collection server did not start.");
});

test("Clear Lake cl061 remains QC-only in a supplied collection", async ({ page }) => {
  const original = new URL("../../data/downloads/clear-lake/USGS-GMEG.2022.cl061.edi", import.meta.url);
  test.skip(!existsSync(original), "Pinned private cl061 original is not available locally.");
  test.setTimeout(480000);
  const field = await readFile(original), synthetic = await readFile(fixture);
  expect(createHash("sha256").update(field).digest("hex"))
    .toBe("90c5c96cd69d6d29c866a768097cb3b38bc20e8b9c143e24bf10b2d253261e83");
  await page.goto("/app?instrument=mt-local");
  await page.getByText("Compare multiple EDI stations", { exact: true }).click();
  await page.getByLabel("EDI station files").setInputFiles([
    { name: "cl061.edi", mimeType: "text/plain", buffer: field },
    { name: "synthetic.edi", mimeType: "text/plain", buffer: synthetic },
  ]);
  await page.getByLabel("Collection impedance units").selectOption("mt");
  await page.getByLabel("Collection time sign").selectOption("+");
  await page.getByLabel("Collection variance convention").selectOption("complex");
  await page.getByRole("button", { name: "Screen station collection" }).click();
  await expect(page.getByLabel("Selected station")).toBeVisible({ timeout: 400000 });
  await page.getByLabel("Selected station").selectOption("0");
  await expect(page.getByText("Exploratory inversion requires a unique station", { exact: false })).toBeVisible();
  await expect(page.getByTestId("mt-local-inverse")).toHaveCount(0);
  const pending = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export collection receipt" }).click();
  const stream = await (await pending).createReadStream();
  const chunks: Buffer[] = [];
  for await (const chunk of stream) chunks.push(Buffer.from(chunk));
  const receipt = JSON.parse(Buffer.concat(chunks).toString());
  expect(receipt.stations[0].preview.id.toLowerCase()).toBe("cl061");
  expect(receipt.stations[0].scores.passes_screen).toBe(false);
  expect(receipt.one_d_inversion_eligible).toBe(false);
});
test.afterAll(() => { server?.kill(); });

test("local collection links measured samples and exports source-bound receipts", async ({ page }) => {
  test.setTimeout(480000);
  const first = await readFile(fixture);
  const second = Buffer.from(first.toString().replaceAll("HALFSPACE_100_NATIVE", "HALFSPACE_100_SECOND"));
  expect(second.equals(first)).toBe(false);
  await page.goto("/app?instrument=mt-local");
  await page.getByText("Compare multiple EDI stations", { exact: true }).click();
  await page.getByLabel("EDI station files").setInputFiles([
    { name: "first.edi", mimeType: "text/plain", buffer: first },
    { name: "second.edi", mimeType: "text/plain", buffer: second },
  ]);
  const run = page.getByRole("button", { name: "Screen station collection" });
  await expect(run).toBeDisabled();
  await page.getByLabel("Collection impedance units").selectOption("mt");
  await page.getByLabel("Collection time sign").selectOption("+");
  await page.getByLabel("Collection variance convention").selectOption("complex");
  await run.click();
  await expect(page.getByLabel("Selected station")).toBeVisible({ timeout: 400000 });
  await page.getByLabel("Selected station").selectOption("1");
  await page.getByLabel("Selected frequency").selectOption({ index: 1 });
  await expect(page.getByText("No station is admitted to M06 inversion.", { exact: false })).toBeVisible();
  await page.getByLabel("Layer model").selectOption("1");
  await page.getByRole("button", { name: "Run exploratory inversion" }).click();
  await expect(page.getByText("Exploratory result", { exact: false })).toBeVisible({ timeout: 185000 });
  await page.getByLabel("Selected station").selectOption("0");
  await expect(page.getByText("Exploratory result", { exact: false })).toHaveCount(0);
  await page.getByLabel("Selected station").selectOption("1");
  await expect(page.getByText("Exploratory result", { exact: false })).toHaveCount(0);
  const pending = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export collection receipt" }).click();
  const stream = await (await pending).createReadStream();
  const chunks: Buffer[] = [];
  for await (const chunk of stream) chunks.push(Buffer.from(chunk));
  const receipt = JSON.parse(Buffer.concat(chunks).toString());
  expect(receipt.one_d_inversion_eligible).toBe(false);
  expect(receipt.official_parser_verified).toBe(false);
  expect(receipt.inversion_performed).toBe(false);
  for (const [i, bytes] of [first, second].entries()) {
    const sha = createHash("sha256").update(bytes).digest("hex");
    expect(receipt.stations[i].status).toBe("screened");
    expect(receipt.stations[i].sha256).toBe(sha);
    expect(receipt.stations[i].preview.browser_execution.original_sha256).toBe(sha);
  }
});
