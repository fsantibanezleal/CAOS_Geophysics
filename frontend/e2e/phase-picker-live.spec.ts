import { test, expect } from "@playwright/test";
import { readFile } from "node:fs/promises";
import { resolve } from "node:path";

const root = resolve("..");
const assetRoot = resolve(root, "data/derived/phase/browser-assets/stead");

test("M13 runs a hash-verified held-out STEAD trace in-browser and exports valid model scores", async ({ page }) => {
  test.setTimeout(120_000);
  await page.addInitScript(() => localStorage.setItem("caos.lang", "en"));

  const manifest = JSON.parse(await readFile(resolve(assetRoot, "manifest.json"), "utf8"));
  const modelHash = manifest.model.sha256 as string;
  const validIndex = manifest.records.findIndex((record: { status: string }) => record.status === "qc-valid");
  const record = manifest.records[validIndex];
  expect(validIndex).toBeGreaterThanOrEqual(0);

  const apiRequests: string[] = [];
  page.on("request", request => {
    if (new URL(request.url()).pathname.startsWith("/api/")) apiRequests.push(request.url());
  });
  await page.goto("/benchmark#phase-picker");
  await page.getByRole("button", { name: "Load reviewed STEAD assets", exact: true }).click();
  const selector = page.getByRole("combobox", { name: "STEAD trace", exact: true });
  await expect(selector.locator("option")).toHaveCount(manifest.records.length);
  await expect(page.getByText(new RegExp(`SHA-256 ${modelHash}`))).toBeVisible();
  await expect(page.getByText(new RegExp(`${record.trace_id}.*qc-valid`))).toBeVisible();
  const attributionLink = page.getByRole("link", { name: "Attribution and changes", exact: true });
  await expect(attributionLink).toHaveAttribute("href", "/data/phase/stead/ATTRIBUTION.md");
  const attributionResponse = await page.request.get("/data/phase/stead/ATTRIBUTION.md");
  expect(attributionResponse.ok()).toBe(true);
  expect(await attributionResponse.text()).toContain("CC BY 4.0");
  expect(await attributionResponse.text()).toContain("These are changes to the source material.");
  const benchmark = page.locator(".phase-benchmark table");
  await expect(benchmark).toContainText("M08");
  await expect(benchmark).toContainText("M13");
  await expect(page.getByText(/6,000 selected STEAD test traces/)).toBeVisible();

  // The retained QC failure is inspectable but cannot be sent to the model.
  const rejectedIndex = manifest.records.findIndex((item: { status: string }) => item.status === "qc-rejected");
  expect(rejectedIndex).toBeGreaterThanOrEqual(0);
  await selector.selectOption(String(rejectedIndex));
  await expect(page.getByRole("button", { name: "Run browser inference", exact: true })).toBeDisabled();
  await expect(page.getByRole("status")).toContainText("QC rejected");

  await selector.selectOption(String(validIndex));
  await page.getByRole("button", { name: "Run browser inference", exact: true }).click();
  await expect(page.getByRole("button", { name: "Export N/P/S scores (.f32)", exact: true })).toBeEnabled({ timeout: 60_000 });
  await expect(page.getByRole("img", { name: "Three measured E N Z components" })).toBeVisible();
  await expect(page.getByRole("img", { name: "Browser-computed N P S scores" })).toBeVisible();
  await expect(page.getByRole("img", { name: "Computed STA/LTA ratio" })).toBeVisible();
  const linkedSample = page.getByRole("slider", { name: "Linked time sample" });
  await linkedSample.fill("1250");
  const plots = page.locator(".phase-plots");
  await expect(plots.locator(".cursor-line")).toHaveCount(3);
  await expect(plots.locator("figure").nth(2).locator("output")).toContainText("STA/LTA");
  await expect(plots.locator("figure").nth(0).locator("output")).toContainText("12.5 s");
  await expect(plots.locator("figure").nth(1).locator("output")).toContainText("12.5 s");
  await expect(page.getByText("Both methods use the same selected waveform.", { exact: false })).toBeVisible();
  const comparisonDownload = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export matched picks (JSON)" }).click();
  const comparison = await comparisonDownload;
  const paired = JSON.parse(await readFile((await comparison.path())!, "utf8"));
  expect(paired.schema).toBe("caos.phase-matched-comparison.v1");
  expect(paired.trace_id).toBe(record.trace_id);
  expect(paired.input.normalized_float32_le_sha256).toMatch(/^[0-9a-f]{64}$/);
  expect(paired.model.sha256).toBe(modelHash);
  expect(paired.analyst_reference_is_ground_truth).toBe(false);
  expect(paired.M08.threshold).toBe(2.5);

  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export N/P/S scores (.f32)", exact: true }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe(`${record.trace_id}-browser-probabilities.f32`);
  const bytes = await readFile((await download.path())!);
  expect(bytes.byteLength).toBe(3 * 6000 * Float32Array.BYTES_PER_ELEMENT);
  const values = new Float32Array(bytes.buffer, bytes.byteOffset, bytes.byteLength / Float32Array.BYTES_PER_ELEMENT);
  for (let i = 0; i < 6000; i++) {
    const n = values[i], p = values[6000 + i], s = values[12000 + i];
    expect(Number.isFinite(n) && Number.isFinite(p) && Number.isFinite(s)).toBe(true);
    expect(n).toBeGreaterThanOrEqual(0); expect(n).toBeLessThanOrEqual(1);
    expect(p).toBeGreaterThanOrEqual(0); expect(p).toBeLessThanOrEqual(1);
    expect(s).toBeGreaterThanOrEqual(0); expect(s).toBeLessThanOrEqual(1);
    expect(Math.abs(n + p + s - 1)).toBeLessThanOrEqual(0.001);
  }
  expect(apiRequests).toEqual([]);
});

test("adversarial: an unsupported local trace is explained and cannot enter inference", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("caos.lang", "en"));
  await page.goto("/benchmark#phase-picker");
  await page.getByRole("button", { name: "Load reviewed STEAD assets", exact: true }).click();
  const run = page.getByRole("button", { name: "Run browser inference", exact: true });
  await expect(run).toBeEnabled({ timeout: 60_000 });

  await page.getByText("Use local model or trace files", { exact: true }).click();
  const invalidTrace = Buffer.from(JSON.stringify({
    schema: "caos.phase-browser-trace.v1",
    sample_rate_hz: 50,
  }));
  await page.getByLabel("Local E/N/Z trace JSON", { exact: true }).setInputFiles({
    name: "unsupported-rate.json",
    mimeType: "application/json",
    buffer: invalidTrace,
  });

  await expect(page.getByRole("alert")).toContainText("Only 100 Hz records are supported");
  await expect(run).toBeDisabled();
  await expect(page.getByRole("button", { name: "Export N/P/S scores (.f32)", exact: true })).toBeDisabled();
});

test("local analyst picks remain separate from inference and survive export", async ({ page }) => {
  test.setTimeout(120_000);
  await page.addInitScript(() => localStorage.setItem("caos.lang", "en"));
  await page.goto("/benchmark#phase-picker");
  await page.getByRole("button", { name: "Load reviewed STEAD assets" }).click();
  const run = page.getByRole("button", { name: "Run browser inference", exact: true });
  await expect(run).toBeEnabled({ timeout: 60_000 });
  await page.getByText("Use local model or trace files", { exact: true }).click();
  const samples = (frequency: number) => Array.from({ length: 6000 }, (_, i) => Math.sin(i * frequency));
  const source = JSON.stringify({ schema: "caos.phase-browser-trace.v1", trace_id: "local-control",
    source: "Authored waveform control", sample_rate_hz: 100, component_order: ["E", "N", "Z"],
    representation: "counts", unit: "counts",
    qc: { components_measured: true, gaps: false, clipped: false, response_corrected: false },
    channels: { E: samples(.11), N: samples(.17), Z: samples(.23) },
    analyst_reference: { P: 7, S: 12, source: "Independent analyst control" } });
  await page.getByLabel("Local E/N/Z trace JSON", { exact: true }).setInputFiles({
    name: "local-control.json", mimeType: "application/json", buffer: Buffer.from(source),
  });
  await run.click();
  await expect(page.getByText(/Supplied analyst reference/)).toBeVisible({ timeout: 60_000 });
  await expect(page.getByRole("img", { name: "Browser-computed N P S scores" })).toBeVisible();
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export matched picks (JSON)" }).click();
  const result = JSON.parse(await readFile((await (await download).path())!, "utf8"));
  const { createHash } = await import("node:crypto");
  expect(result.input.original_file.sha256).toBe(createHash("sha256").update(source).digest("hex"));
  expect(result.analyst_reference_s).toEqual({ P: 7, S: 12 });
  expect(result.analyst_reference_source).toBe("Independent analyst control");
  expect(result.analyst_reference_is_ground_truth).toBe(false);
});
