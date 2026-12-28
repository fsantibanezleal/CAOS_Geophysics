import { expect, test } from "@playwright/test";
import { spawn, type ChildProcess } from "node:child_process";
import { createHash } from "node:crypto";
import { fileURLToPath } from "node:url";

const origin = "http://127.0.0.1:4341";
let server: ChildProcess;
test.use({ baseURL: origin, channel: "msedge" });
test.beforeAll(async () => {
  server = spawn(process.execPath, ["node_modules/vite/bin/vite.js", "--host", "127.0.0.1", "--port", "4341", "--strictPort"],
    { cwd: fileURLToPath(new URL("../", import.meta.url)), stdio: "ignore", windowsHide: true });
  for (let i = 0; i < 120; i++) {
    if (server.exitCode !== null) throw new Error("Profile QC server exited.");
    try { if ((await fetch(origin)).ok) return; } catch { /* wait for Vite */ }
    await new Promise(resolve => setTimeout(resolve, 500));
  }
  throw new Error("Profile QC server did not start.");
});
test.afterAll(() => { server?.kill(); });

const ohm = "# A Wenner array with 2m was applied.\n8# Number of sensors\n#x z\n" +
  Array.from({ length: 8 }, (_, i) => `${2*i} 0\n`).join("") + "5# Number of data\n#a b m n R\n" +
  Array.from({ length: 5 }, (_, i) => `${i+1} ${i+4} ${i+2} ${i+3} ${1+i/10}\n`).join("");
const sgt = "5 # shot/geophone points\n#x y\n0 0\n1 0\n2 0.1\n3 0\n4 0\n" +
  "4 # measurements\n#s g t\n1 2 0.001\n1 3 0.002\n3 1 0.0021\n5 3 0.002\n";

test("screen both local profile formats, inspect rows and export source-bound QC", async ({ page }) => {
  test.setTimeout(360000);
  const posts: string[] = [];
  page.on("request", req => { if (req.method() === "POST") posts.push(req.url()); });
  await page.goto("/app?instrument=profile-qc");
  const run = page.getByRole("button", { name: "Run local profile QC" });
  await expect(run).toBeDisabled();
  for (const [label, value] of Object.entries({ "Source identifier": "analytic-control", "Source citation": "Authored test control",
    "Rights holder": "Test author", "Horizontal reference or local frame": "Local test x" }))
    await page.getByLabel(label).fill(value);
  await page.getByLabel("I have permission to process this file locally.").check();
  for (const [format, name, content, vertical, unitsLabel, count] of [
    ["pygimli-ert-ohm", "control.ohm", ohm, "up", "Coordinates are metres, z is up, and R is in ohms.", 5],
    ["pygimli-traveltime-sgt", "control.sgt", sgt, "unknown", "Coordinates are metres and arrival times are seconds.", 4],
  ] as const) {
    await page.getByLabel("Profile format").selectOption(format);
    await page.getByLabel("Original profile file").setInputFiles({ name, mimeType: "text/plain", buffer: Buffer.from(content) });
    await page.getByLabel("Vertical axis convention").selectOption(vertical);
    await page.getByLabel(unitsLabel).check();
    await run.click();
    await expect(page.getByText("Local QC complete", { exact: true }).or(page.getByRole("alert"))).toBeVisible({ timeout: 185000 });
    if (await page.getByRole("alert").count()) throw new Error(await page.getByRole("alert").innerText());
    if (format === "pygimli-ert-ohm") {
      await expect(page.getByRole("img", { name: "ERT midpoint and current span reference" }).locator("circle")).toHaveCount(count);
      await expect(page.getByText(/k = 12\.5664 m/)).toBeVisible();
    } else await expect(page.getByRole("heading", { name: "Flat-halfspace reference" })).toHaveCount(0);
    await page.getByRole("button", { name: "Next row" }).click();
    await expect(page.getByLabel("Measurement row (zero-based)")).toHaveValue("1");
    const pending = page.waitForEvent("download");
    await page.getByRole("button", { name: "Export local QC receipt" }).click();
    const stream = await (await pending).createReadStream(), chunks: Buffer[] = [];
    for await (const chunk of stream) chunks.push(Buffer.from(chunk));
    const receipt = JSON.parse(Buffer.concat(chunks).toString());
    expect(receipt.source.sha256).toBe(createHash("sha256").update(content).digest("hex"));
    expect(receipt.screen.arrays[format === "pygimli-ert-ohm" ? "resistance_ohm" : "time_s"]).toHaveLength(count);
    expect(receipt.screen.uncertainty.values).toBeNull();
    expect(receipt.model_eligible).toBe(false);
    if (format === "pygimli-ert-ohm") {
      expect(receipt.flat_reference.topography_used).toBe(false);
      expect(receipt.flat_reference.rows).toHaveLength(count);
      expect(receipt.flat_reference.rows[0].factor_m).toBeCloseTo(4 * Math.PI, 10);
    } else expect(receipt.flat_reference).toBeUndefined();
    expect(receipt.execution.source_sha256.profile_qc).toMatch(/^[a-f0-9]{64}$/);
  }
  await page.getByLabel("Original profile file").setInputFiles({ name: "invalid.sgt", mimeType: "text/plain", buffer: Buffer.from("invalid") });
  await expect(page.getByText("Local QC complete", { exact: true })).toHaveCount(0);
  await run.click();
  await expect(page.getByRole("alert")).toBeVisible({ timeout: 185000 });
  expect(posts).toEqual([]);
});
