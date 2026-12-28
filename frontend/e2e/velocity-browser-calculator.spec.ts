import { createHash } from "node:crypto";
import { mkdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { test, expect } from "@playwright/test";
import { courseQaPaths } from "./m01-course-output";
import { fileURLToPath } from "node:url";
import { readFileSync as readControlFile } from "node:fs";

const qa = courseQaPaths(process.env.GEOPHYSICS_VELOCITY_CALCULATOR_QA_OUTPUT,
  process.env.GEOPHYSICS_VELOCITY_CALCULATOR_QA_RUN ?? "run-01",
  fileURLToPath(new URL("../", import.meta.url)), "GEOPHYSICS_VELOCITY_CALCULATOR_QA_OUTPUT");

function requestBytes() {
  const f = (i: number) => i / 7;
  const left = Array.from({ length: 8 }, (_, i) => [0, (.08 + .84 * f(i)) * 800] as const);
  const right = Array.from({ length: 8 }, (_, i) => [800, (.1 + .8 * f(i)) * 800] as const);
  const top = Array.from({ length: 8 }, (_, i) => [(.08 + .84 * f(i)) * 800, 0] as const);
  const bottom = Array.from({ length: 8 }, (_, i) => [(.1 + .8 * f(i)) * 800, 800] as const);
  const rays = [...left.flatMap(([x, z]) => right.map(([xr, zr]) => [x, z, xr, zr])),
    ...top.flatMap(([x, z]) => bottom.map(([xr, zr]) => [x, z, xr, zr]))];
  const times = rays.map(([x0, z0, x1, z1], i) => {
    const dx = x1 - x0, dz = z1 - z0, ts = [0, 1];
    for (let k = 1; k < 16; k++) { const edge = k * 50; if (dx !== 0) ts.push((edge - x0) / dx); if (dz !== 0) ts.push((edge - z0) / dz); }
    const sorted = [...new Set(ts.filter(t => t >= 0 && t <= 1))].sort((a, b) => a - b), length = Math.hypot(dx, dz);
    let time = 0;
    for (let k = 0; k < sorted.length - 1; k++) { const mid = (sorted[k] + sorted[k + 1]) / 2, iz = Math.max(0, Math.min(15, Math.floor((z0 + mid * dz) / 50))); time += (sorted[k + 1] - sorted[k]) * length / (2000 + .35 * ((iz + .5) * 50)); }
    return time + .0004 * Math.sin(i * 1.7);
  });
  return Buffer.from(JSON.stringify({ schema: "geophysics.velocity-user-data/v1", id: "browser-parameter-control",
    source: { citation: "Authored numerical parity control", rights: "owner-permitted", scope: "synthetic-control" },
    frame: "local-x-z-down", units: { distance: "m", time: "s", velocity: "m/s" },
    ray_ids: rays.map((_, i) => `ray-${String(i).padStart(3, "0")}`), rays_m: rays,
    times_s: times, sigma_s: rays.map(() => .001), lambda: 25 }));
}

test("adversarial: v3.1 runs its pinned model, comparator and projection entirely in the browser", async ({ page }) => {
  const apiRequests: string[] = [], errors: string[] = [];
  page.on("pageerror", error => errors.push(error.message));
  page.on("request", request => { if (request.url().includes("/api/")) apiRequests.push(request.url()); });
  await page.addInitScript(() => { localStorage.setItem("caos.lang", "en"); localStorage.setItem("caos.theme", "light"); });
  await page.goto("/?instrument=velocity-local");
  await page.getByLabel("First-arrival request JSON").setInputFiles({ name: "arrivals.json", mimeType: "application/json", buffer: requestBytes() });
  await page.getByRole("checkbox", { name: /Run M12 v3.1 residual refinement/ }).check();
  await page.getByRole("checkbox", { name: /Compute a selected-cell resolution response/ }).check();
  await page.getByRole("checkbox", { name: /Calculate a regularization trade-off curve/ }).check();
  await page.getByRole("button", { name: "Calculate locally in browser" }).click();
  const model = page.getByRole("combobox", { name: "Velocity result" });
  await expect(model).toBeVisible();
  await expect(model.locator("option")).toHaveCount(4);
  await model.selectOption("v31-projected");
  await expect(page.getByText(/Maximum ray-time change/)).toBeVisible();
  await page.getByRole("combobox", { name: "Scientific view" }).selectOption("change");
  await expect(page.getByText(/Accuracy requires independent truth/)).toBeVisible();
  await page.getByRole("button", { name: "Next ray" }).click();
  await expect(page.getByRole("combobox", { name: "Selected ray" })).toHaveValue("1");
  await page.getByRole("combobox", { name: "Scientific view" }).selectOption("times");
  await page.getByRole("combobox", { name: "Scientific view" }).selectOption("resolution");
  await page.locator('canvas[aria-label="Linearized resolution response"]').click({ position: { x: 5, y: 5 } });
  await expect(page.getByText(/Target cell 0 · Resolution diagonal/)).toBeVisible();
  const [download] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Export browser result JSON" }).click()]);
  const stream = await download.createReadStream();
  const chunks: Buffer[] = [];
  for await (const chunk of stream) chunks.push(Buffer.from(chunk));
  const result = JSON.parse(Buffer.concat(chunks).toString("utf8"));
  expect(result.residual_v31.onnx_sha256).toBe("4a88b3f10969fc4e783f08f03ccabb3e7790cf7c6bb322225b673fa212ac2e69");
  expect(result.residual_v31_baseline.lambda).toBe(100);
  expect(result.residual_v31_projected.diagnostics.max_ray_change_s).toBeLessThan(1e-6);
  expect(result.point_spread.target_cell).toBe(0);
  expect(result.point_spread.response).toHaveLength(16);
  expect(result.tradeoff.points).toHaveLength(5);
  result.residual_v31_projected.predicted_s.forEach((v: number, i: number) => expect(Math.abs(v - result.residual_v31_baseline.predicted_s[i])).toBeLessThan(1e-6));
  expect(apiRequests).toEqual([]); expect(errors).toEqual([]);
  await page.getByText("Verify a browser result export").click();
  const replay = page.getByLabel("Browser result JSON");
  await replay.setInputFiles({ name: "result.json", mimeType: "application/json", buffer: Buffer.concat(chunks) });
  await page.getByRole("button", { name: "Replay and verify" }).click();
  await expect(page.getByText(/Numerical replay matches/)).toBeVisible();
  result.velocity_m_s[0][0] += 1;
  await replay.setInputFiles({ name: "tampered.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(result)) });
  await page.getByRole("button", { name: "Replay and verify" }).click();
  await expect(page.getByText(/Replay rejected or differs/)).toBeVisible();
});

test("v3.1 browser inference agrees with independent NumPy/PyTorch controls", async ({ page }) => {
  const controls = JSON.parse(readControlFile(new URL("../src/test/velocity-v31-controls.json", import.meta.url), "utf8")) as {
    name: string; rays: number[][]; times: number[]; baseline: number[]; torch_velocity_m_s: number[];
  }[];
  await page.addInitScript(() => { localStorage.setItem("caos.lang", "en"); });
  await page.goto("/?instrument=velocity-local");
  for (const control of controls) {
    const input = { schema: "geophysics.velocity-user-data/v1", id: control.name,
      source: { citation: "Independent numerical control", rights: "CC0", scope: "synthetic-control" },
      frame: "local-x-z-down", units: { distance: "m", time: "s", velocity: "m/s" },
      ray_ids: control.rays.map((_, i) => `r${i}`), rays_m: control.rays, times_s: control.times,
      sigma_s: control.times.map(() => .001), lambda: 100 };
    await page.getByLabel("First-arrival request JSON").setInputFiles({ name: `${control.name}.json`, mimeType: "application/json", buffer: Buffer.from(JSON.stringify(input)) });
    await page.getByRole("checkbox", { name: /Run M12 v3.1 residual refinement/ }).check();
    await page.getByRole("button", { name: "Calculate locally in browser" }).click();
    await expect(page.getByRole("heading", { name: `${control.name} · computed on this device` })).toBeVisible();
    const [download] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Export browser result JSON" }).click()]);
    const stream = await download.createReadStream(), chunks: Buffer[] = [];
    for await (const chunk of stream) chunks.push(Buffer.from(chunk));
    const result = JSON.parse(Buffer.concat(chunks).toString("utf8"));
    const base: number[] = result.residual_v31_baseline.velocity_m_s.flat();
    const velocity: number[] = result.residual_v31.velocity_m_s.flat();
    expect(Math.max(...base.map((v, i) => Math.abs(v - control.baseline[i])))).toBeLessThan(2e-7);
    expect(control.torch_velocity_m_s).toBeDefined();
    expect(Math.max(...velocity.map((v, i) => Math.abs(v - control.torch_velocity_m_s![i])))).toBeLessThan(.01);
  }
});

test("user changes λ, browser reruns the submitted acquisition and exports both input identities", async ({ browser }) => {
  mkdirSync(qa.evidence, { recursive: true });
  const errors: string[] = [], apiRequests: string[] = [];
  const source = requestBytes(), sourceHash = createHash("sha256").update(source).digest("hex");

  for (const [viewport, width, height] of [["desktop", 1440, 960], ["phone", 390, 844]] as const) {
    const context = await browser.newContext({ viewport: { width, height } });
    await context.addInitScript(() => {
      localStorage.setItem("caos.lang", "en");
      localStorage.setItem("caos.theme", "light");
    });
    const page = await context.newPage();
    page.on("pageerror", error => errors.push(error.message));
    page.on("request", request => { if (request.url().includes("/api/")) apiRequests.push(request.url()); });
    await page.goto("/?instrument=velocity-local");
    await expect(page.getByRole("heading", { name: "Calculate supplied first-arrival data" })).toBeVisible();
    await page.getByLabel("First-arrival request JSON").setInputFiles({
      name: "user-first-arrivals.json", mimeType: "application/json", buffer: source,
    });
    const lambda = page.getByRole("spinbutton", { name: "Regularization weight λ" });
    await expect(lambda).toHaveValue("25");
    const m12 = page.getByRole("checkbox", { name: /Also run the experimental M12 residual CNN/ });
    await m12.check();
    await expect(page.getByText(/failed its frozen joint held-out comparison/)).toBeVisible();
    const calculate = page.getByRole("button", { name: "Calculate locally in browser" });
    await calculate.click();
    const calculator = page.locator("[data-testid=velocity-browser-calculator]");
    await expect(calculator.getByText(/WRMS/)).toBeVisible();
    await expect(calculator).toContainText("λ 25");
    await expect(calculator).toContainText("projected KKT relative residual");
    const modelChoice = page.getByRole("combobox", { name: "Velocity result" });
    await expect(modelChoice.locator("option")).toHaveCount(3);
    await modelChoice.selectOption("m12");
    await expect(page.getByRole("alert")).toContainText("exploratory-unvalidated");
    await expect(page.getByRole("alert")).toContainText("92e5a3cc5bc70d81c122a1d64c2b4bd722eed47cfa55e2f2473f755cf499f261");
    await modelChoice.selectOption("projected");
    await expect(calculator).toContainText("Box/null-space projection");
    await expect(calculator).toContainText("separate v3.1 offline study does not validate this combination");
    await page.screenshot({ path: join(qa.evidence, `${viewport}-${width}-lambda-25.png`) });
    const [firstDownload] = await Promise.all([page.waitForEvent("download"),
      page.getByRole("button", { name: "Export browser result JSON" }).click()]);
    const firstPath = join(qa.evidence, `${viewport}-lambda-25.json`); await firstDownload.saveAs(firstPath);
    const first = JSON.parse(readFileSync(firstPath, "utf8"));
    expect(first.schema).toBe("geophysics.velocity-browser-result/v2");
    expect(first.solver).toBe("Deterministic primal active-set box-QP with projected KKT gate");
    expect(first.metrics.kkt_relative).toBeLessThanOrEqual(first.metrics.kkt_relative_tolerance);

    await lambda.fill("1000");
    await calculate.click();
    await expect(page.locator("[data-testid=velocity-browser-calculator]")).toContainText("λ 1000");
    await modelChoice.selectOption("m12");
    await expect(page.getByRole("alert")).toContainText("exploratory-unvalidated");
    await page.screenshot({ path: join(qa.evidence, `${viewport}-${width}-lambda-1000.png`) });
    const [secondDownload] = await Promise.all([page.waitForEvent("download"),
      page.getByRole("button", { name: "Export browser result JSON" }).click()]);
    const secondPath = join(qa.evidence, `${viewport}-lambda-1000.json`); await secondDownload.saveAs(secondPath);
    const second = JSON.parse(readFileSync(secondPath, "utf8"));
    expect(second.schema).toBe("geophysics.velocity-browser-result/v2");
    expect(second.metrics.kkt_relative).toBeLessThanOrEqual(second.metrics.kkt_relative_tolerance);

    expect(first.provenance.source_file_sha256).toBe(sourceHash);
    expect(second.provenance.source_file_sha256).toBe(sourceHash);
    expect(first.provenance.effective_request_sha256).toBe(createHash("sha256").update(JSON.stringify(first.request)).digest("hex"));
    expect(second.provenance.effective_request_sha256).toBe(createHash("sha256").update(JSON.stringify(second.request)).digest("hex"));
    expect(first.request.lambda).toBe(25); expect(second.request.lambda).toBe(1000);
    expect(first.provenance.effective_request_sha256).not.toBe(second.provenance.effective_request_sha256);
    expect(first.velocity_m_s).not.toEqual(second.velocity_m_s);
    expect(first.predicted_s).not.toEqual(second.predicted_s);
    expect(first.learned.status).toBe("exploratory-unvalidated");
    expect(first.projected.diagnostics.max_ray_change_s).toBeLessThan(1e-6);
    expect(first.projected.predicted_s).toHaveLength(first.request.ray_ids.length);
    first.projected.predicted_s.forEach((v: number, i: number) => expect(Math.abs(v - first.predicted_s[i])).toBeLessThan(1e-6));
    expect(second.learned.status).toBe("exploratory-unvalidated");
    expect(first.learned.checkpoint_sha256).toBe("23d51c42b079f37c85fe77796556962e9b7f4f2fe179650a329641a6faa9ded1");
    expect(first.learned.onnx_sha256).toBe("92e5a3cc5bc70d81c122a1d64c2b4bd722eed47cfa55e2f2473f755cf499f261");
    expect(first.learned.velocity_m_s).toEqual(second.learned.velocity_m_s);
    expect(first.learned.predicted_s).toEqual(second.learned.predicted_s);
    expect(first.learned.supported_cells).toHaveLength(16);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true);
    expect(errors).toEqual([]); expect(apiRequests).toEqual([]);
    await context.close();
  }
});

test("synthetic CSV requires explicit provenance declarations and runs locally without API traffic", async ({ page }) => {
  const errors: string[] = [], apiRequests: string[] = [];
  page.on("pageerror", error => errors.push(error.message));
  page.on("request", request => { if (request.url().includes("/api/")) apiRequests.push(request.url()); });
  const source = JSON.parse(requestBytes().toString("utf8"));
  const csv = Buffer.from(["ray_id,sx_m,sz_m,rx_m,rz_m,time_s,sigma_s",
    ...source.ray_ids.map((id: string, i: number) => [id, ...source.rays_m[i], source.times_s[i], source.sigma_s[i]].join(","))].join("\r\n") + "\r\n");
  const sourceHash = createHash("sha256").update(csv).digest("hex");
  await page.goto("/?instrument=velocity-local");
  await page.getByRole("button", { name: "Calculate supplied data in browser" }).click();
  await page.getByRole("combobox", { name: "Input format" }).selectOption("csv");
  await page.getByLabel("CSV with original first-arrival rows").setInputFiles({
    name: "field-first-arrivals.csv", mimeType: "text/csv", buffer: csv,
  });
  await page.getByLabel("Case identifier").fill("synthetic-control-01");
  await page.getByLabel("Source citation or owner description").fill("Authored synthetic first-arrival control");
  const mappings: Record<string, string> = {
    "Ray identifier": "ray_id", "Source x [m]": "sx_m", "Source z [m]": "sz_m",
    "Receiver x [m]": "rx_m", "Receiver z [m]": "rz_m", "Observed time [s]": "time_s",
    "Declared sigma [s]": "sigma_s",
  };
  for (const [label, column] of Object.entries(mappings)) await page.getByLabel(label).selectOption(column);
  await page.getByRole("button", { name: "Calculate locally in browser" }).click();
  const calculator = page.locator("[data-testid=velocity-browser-calculator]");
  await expect(calculator).toContainText("Declare the source citation, rights and data scope before calculating.");
  await page.getByLabel("Declared rights").selectOption("owner-permitted");
  await page.getByLabel("Data scope").selectOption("synthetic-control");
  await page.getByRole("button", { name: "Calculate locally in browser" }).click();
  await expect(calculator).toContainText("synthetic-control-01 · computed on this device");
  await expect(calculator).toContainText(sourceHash);
  const [download] = await Promise.all([page.waitForEvent("download"),
    page.getByRole("button", { name: "Export browser result JSON" }).click()]);
  const output = JSON.parse(readFileSync(await download.path() as string, "utf8"));
  expect(output.request.id).toBe("synthetic-control-01");
  expect(output.request.source.scope).toBe("synthetic-control");
  expect(output.request.ray_ids).toEqual(source.ray_ids);
  expect(output.provenance.source_filename).toBe("field-first-arrivals.csv");
  expect(output.provenance.source_file_sha256).toBe(sourceHash);
  expect(output.provenance.effective_request_sha256).toBe(createHash("sha256").update(JSON.stringify(output.request)).digest("hex"));
  expect(output.metrics.kkt_relative).toBeLessThanOrEqual(output.metrics.kkt_relative_tolerance);
  expect(errors).toEqual([]); expect(apiRequests).toEqual([]);
});
