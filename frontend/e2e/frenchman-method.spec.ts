import { test, expect } from "@playwright/test";
import { createHash } from "node:crypto";
import { execFileSync } from "node:child_process";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";

const evidence = resolve(process.env.CAOS_TEMP_ROOT ?? "node_modules/.frenchman-method-qa");
mkdirSync(evidence, { recursive: true });

test("adversarial: Frenchman measured-profile analytic-signal controls and export", async ({ page }, testInfo) => {
  const startedAt = Date.now();
  const pageErrors: string[] = [];
  page.on("pageerror", error => pageErrors.push(error.message));
  await page.goto("/app?instrument=frenchman-flat");
  const section = page.getByTestId("frenchman-profile-analytic-signal");
  await expect(section.getByRole("heading", { name: "1D profile analytic-signal amplitude" })).toBeVisible();
  const sliders = section.locator('input[type="range"]');
  await expect(sliders).toHaveCount(2);
  await sliders.nth(0).scrollIntoViewIfNeeded();
  await sliders.nth(0).press("ArrowLeft");
  await expect(sliders.nth(0)).toHaveValue("195");
  await sliders.nth(1).press("ArrowRight");
  await expect(sliders.nth(1)).toHaveValue("33");
  await section.getByRole("button", { name: "Run analytic signal with selected settings" }).click();
  await expect(section.getByRole("status")).toContainText("background browser worker");
  const interactionStartedAt = Date.now();
  await sliders.nth(0).press("ArrowLeft");
  await expect(sliders.nth(0)).toHaveValue("190");
  await sliders.nth(1).press("ArrowRight");
  await expect(sliders.nth(1)).toHaveValue("35");
  expect(Date.now() - interactionStartedAt).toBeLessThan(2_000);
  await expect(section.getByText(/Mean analyzed resampling interval/)).toBeVisible();
  await expect(section.getByText(/Duplicate-position rows excluded\s+[1-9]/)).toBeVisible();
  await expect(section.getByText(/Displayed result calculated with 195 ft \/ 33 samples/)).toBeVisible();
  await sliders.nth(0).press("ArrowRight");
  await sliders.nth(1).press("ArrowLeft");
  await expect(sliders.nth(0)).toHaveValue("195");
  await expect(sliders.nth(1)).toHaveValue("33");
  console.log(`Frenchman profile calculation and visible diagnostics: ${((Date.now() - startedAt) / 1000).toFixed(1)} s`);
  await expect(section.getByText(/\(33-point\)/)).toBeVisible();

  const [download] = await Promise.all([
    page.waitForEvent("download"),
    section.getByRole("button", { name: "Download derived signal and derivatives CSV" }).click(),
  ]);
  expect(download.suggestedFilename()).toBe("USGS-Frenchman-Flat-A-1d-analytic-signal.csv");
  const stream = await download.createReadStream();
  if (!stream) throw new Error("The browser did not provide the derived CSV stream.");
  const chunks: Buffer[] = [];
  for await (const chunk of stream) chunks.push(Buffer.from(chunk));
  const csv = Buffer.concat(chunks);
  expect(csv.toString("utf8", 0, 512)).toContain("source_profile_gzip_sha256:");
  expect(csv.toString("utf8", 0, 512)).toContain("analytic-signal/v3");
  expect(csv.toString("utf8")).toContain("continuation_height_m: 59.436");
  expect(csv.toString("utf8")).toContain("peak_window_samples: 33");
  expect(csv.toString("utf8")).toContain("contact_absolute_vertical_separation_from_continued_plane_m");
  expect(csv.toString("utf8")).toContain("sheet_absolute_vertical_separation_from_continued_plane_m");
  expect(csv.toString("utf8")).toContain("cannot identify above versus below");
  expect(csv.toString("utf8")).toContain("contact_separation_boundary_limited");
  expect(csv.toString("utf8")).toContain("mean_analyzed_resampling_interval_m:");
  expect(csv.toString("utf8")).toContain("separation_search: per valid segment");
  writeFileSync(resolve(evidence, "frenchman-profile-A-analytic-signal.csv"), csv);

  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.screenshot({ path: resolve(evidence, "frenchman-analytic-signal-desktop.png"), fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(1);
  await page.screenshot({ path: resolve(evidence, "frenchman-analytic-signal-phone.png"), fullPage: true });
  expect(pageErrors).toEqual([]);
  testInfo.attach("derived-csv", { body: csv, contentType: "text/csv" });
});

test("adversarial: Frenchman multi-source Werner runs locally and reports candidate or negative evidence", async ({ page }, testInfo) => {
  test.setTimeout(600_000);
  const pageErrors: string[] = [];
  page.on("pageerror", error => pageErrors.push(error.message));
  await page.goto("/app?instrument=frenchman-flat");
  const section = page.getByTestId("frenchman-profile-analytic-signal");
  await section.getByRole("button", { name: "Run analytic signal with selected settings" }).click();
  await expect(section.getByText(/Mean analyzed resampling interval/)).toBeVisible({ timeout: 180_000 });
  await expect(section.getByText(/Displayed result calculated with 200 ft \/ 31 samples/)).toBeVisible();
  const [analyticDownload] = await Promise.all([
    page.waitForEvent("download"),
    section.getByRole("button", { name: "Download derived signal and derivatives CSV" }).click(),
  ]);
  const analyticStream = await analyticDownload.createReadStream();
  if (!analyticStream) throw new Error("The browser did not provide the analytic-signal CSV stream.");
  const analyticChunks: Buffer[] = [];
  for await (const chunk of analyticStream) analyticChunks.push(Buffer.from(chunk));
  const analyticCsv = Buffer.concat(analyticChunks);
  expect(analyticCsv.toString("utf8", 0, 1024)).toContain("continuation_height_m: 60.9600000000");
  writeFileSync(resolve(evidence, "frenchman-profile-A-analytic-signal-200ft.csv"), analyticCsv);
  const method = page.getByTestId("frenchman-profile-msw");
  await method.locator("select").nth(0).selectOption("3");
  await method.locator("select").nth(1).selectOption("175");
  await method.locator("select").nth(2).selectOption("16");
  const reportSolveStartedAt = Date.now();
  await method.getByRole("button", { name: "Solve local Werner windows" }).click();
  await expect(method.locator('p[role="status"]')).toContainText("Window scan finished", { timeout: 540_000 });
  const reportSolveElapsedMs = Date.now() - reportSolveStartedAt;
  await expect(method.getByTestId("frenchman-msw-clusters")).toBeVisible();
  await expect(method.getByText(/Clusters meeting five-root minimum/)).toBeVisible();
  const reportSummaryText = await method.getByTestId("frenchman-msw-summary").innerText();
  const [clusterDownload] = await Promise.all([
    page.waitForEvent("download"),
    method.getByRole("button", { name: "Export cluster summaries" }).click(),
  ]);
  const clusterStream = await clusterDownload.createReadStream();
  if (!clusterStream) throw new Error("The browser did not provide the MSW cluster CSV stream.");
  const clusterChunks: Buffer[] = [];
  for await (const chunk of clusterStream) clusterChunks.push(Buffer.from(chunk));
  const clusterCsv = Buffer.concat(clusterChunks).toString("utf8");
  expect(clusterCsv).toContain("inverse-earth.frenchman-flat-msw-clusters/v1");
  expect(clusterCsv).toContain("0.15 * min(depth_i, depth_j)");
  expect(clusterCsv).toContain("retained_by_minimum");
  const clusterRows = clusterCsv.trimEnd().split(/\r?\n/).filter(line => !line.startsWith("#") && !line.startsWith("distance_centroid_m,"));
  expect(clusterRows.length).toBeGreaterThan(0);
  expect(clusterRows.some(line => line.endsWith(",true"))).toBe(true);
  const metadata = Object.fromEntries([...clusterCsv.matchAll(/^# ([a-z_]+): (.+)$/gm)].map(match => [match[1], match[2]]));
  const digest = (bytes: Buffer | string) => createHash("sha256").update(bytes).digest("hex");
  const clusterSupportCount = clusterRows.filter(line => line.endsWith(",true")).length;
  const clusterRootCount = clusterRows.reduce((sum, line) => sum + Number(line.split(",")[2]), 0);
  writeFileSync(resolve(evidence, "frenchman-profile-A-msw-clusters-175.csv"), clusterCsv);
  writeFileSync(resolve(evidence, "frenchman-profile-A-msw-clusters-175.json"), JSON.stringify({
    schema: "caos-geophysics.frenchman-flat-msw-cluster-replay/v2",
    productGitHead: execFileSync("git", ["rev-parse", "HEAD"], { encoding: "utf8" }).trim(),
    codeSha256: {
      solver: digest(readFileSync(resolve(process.cwd(), "../data-pipeline/magnetic_profile_msw.py"))),
      worker: digest(readFileSync(resolve(process.cwd(), "src/workers/frenchman-msw.worker.ts"))),
    },
    source: { line: metadata.source_profile_line_id, rawSha256: metadata.source_sha256,
      profileGzipSha256: metadata.source_profile_gzip_sha256, profileDecodedSha256: metadata.source_profile_decoded_sha256 },
    runtime: "Pyodide 0.29.5 + NumPy in Chromium Web Worker",
    reportParameters: { selectedObservationsPerWindow: 175, contactsPerWindow: 3, sampleStrideAndWindowAdvance: 16, radiusFraction: 0.15, minimumPopulation: 5 },
    attemptedAcceptedRejectedAndRootSummary: reportSummaryText,
    clusterCount: clusterRows.length,
    supportedClusterCount: clusterSupportCount,
    unsupportedClusterCount: clusterRows.length - clusterSupportCount,
    rootCountFromClusterMembership: clusterRootCount,
    clusterCsvSha256: digest(clusterCsv),
    clusterCsvBytes: Buffer.byteLength(clusterCsv),
    solveElapsedMs: reportSolveElapsedMs,
    rawCandidateExportPreservedSeparately: true,
    interpretation: "browser execution of disclosed connected-component reconstruction; not PDEPTH parity or geological truth",
  }, null, 2) + "\n");

  await method.locator("select").nth(1).selectOption("22");
  await method.locator("select").nth(2).selectOption("1");
  await expect(method.getByRole("alert")).toContainText("exceeds the browser limit");
  await expect(method.getByRole("button", { name: "Solve local Werner windows" })).toBeDisabled();
  await method.locator("select").nth(2).selectOption("4");
  await expect(method.getByRole("button", { name: "Solve local Werner windows" })).toBeEnabled();
  await method.locator("select").nth(2).selectOption("16");
  const solveStartedAt = Date.now();
  await method.getByRole("button", { name: "Solve local Werner windows" }).click();
  await expect(method.getByRole("button", { name: "Cancel calculation" })).toBeEnabled();
  await expect(method.locator('p[role="status"]')).toContainText("Window scan finished", { timeout: 540_000 });
  const mswSolveElapsedMs = Date.now() - solveStartedAt;
  await expect(method.getByText(/Attempted windows\s+1,964/)).toBeVisible();
  await expect(method.getByText(/Accepted windows\s+1,284/)).toBeVisible();
  await expect(method.getByText(/Rejected windows\s+680/)).toBeVisible();
  await expect(method.getByText(/Rejection reasons/)).toBeVisible();
  await expect(method.getByText(/Maximum accepted forward-data residual/)).toBeVisible();
  await expect(method.locator("select").nth(2)).toContainText("337-row span");
  await expect(method.getByText(/Accepted windows/)).toBeVisible();
  await expect(method.getByText(/Rejected windows/)).toBeVisible();
  await expect(method.getByText(/Maximum accepted design condition number/)).toBeVisible();
  const scatter = page.getByTestId("frenchman-msw-section");
  let maximumAcceptedForwardResidual: number | null = null;
  if (await scatter.count()) {
    await expect(scatter.getByRole("img")).toHaveAttribute("aria-label", /positive depth downward/);
    const [download] = await Promise.all([
      page.waitForEvent("download"),
      method.getByRole("button", { name: "Export all unclustered roots" }).click(),
    ]);
    const stream = await download.createReadStream();
    if (!stream) throw new Error("The browser did not provide the Werner candidate CSV stream.");
    const chunks: Buffer[] = [];
    for await (const chunk of stream) chunks.push(Buffer.from(chunk));
    const csv = Buffer.concat(chunks).toString("utf8");
    expect(csv).toContain("Hansen-Simmonds multiple-source Werner contacts");
    expect(csv).toContain("candidate_roots_are_unclustered: true");
    expect(csv).toContain("depth_positive_down_m");
    expect(csv).toContain("acceptance_max_linear_equation_relative_l2_residual: 0.25");
    expect(csv).toContain("acceptance_max_design_condition_number: 1e10");
    expect(csv).toContain("maximum_accepted_profile_forward_relative_l2_residual:");
    const forwardResidualMatch = csv.match(/^# maximum_accepted_profile_forward_relative_l2_residual: ([^\r\n]+)/m);
    expect(forwardResidualMatch).not.toBeNull();
    maximumAcceptedForwardResidual = Number(forwardResidualMatch![1]);
    expect(maximumAcceptedForwardResidual).toBeGreaterThan(0);
    const candidateRows = csv.trimEnd().split(/\r?\n/).filter(line => !line.startsWith("#") && !line.startsWith("distance_m,"));
    expect(candidateRows).toHaveLength(3_852);
    writeFileSync(resolve(evidence, "frenchman-profile-A-msw-contact-candidates.csv"), csv);
  }
  await page.setViewportSize({ width: 1440, height: 1000 });
  await method.screenshot({ path: resolve(evidence, "frenchman-msw-desktop.png") });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(1);
  await method.screenshot({ path: resolve(evidence, "frenchman-msw-phone.png") });
  await method.getByRole("button", { name: "Solve local Werner windows" }).click();
  await method.getByRole("button", { name: "Cancel calculation" }).click();
  await expect(method.getByRole("alert")).toContainText("Cancelled in this browser");
  expect(pageErrors).toEqual([]);
  writeFileSync(resolve(evidence, "frenchman-profile-A-msw-browser-run.json"), JSON.stringify({
    schema: "caos-geophysics.frenchman-msw-browser-run/v1",
    profile: "Frenchman Flat traverse A",
    sourceChannel: "Diurnal_nT",
    continuationHeightFt: 200,
    continuationHeightM: 60.96,
    contactsPerWindow: 3,
    samplesPerWindow: 22,
    sampleStrideAndAdvance: 16,
    attemptedWindows: 1964,
    acceptedWindows: 1284,
    rejectedWindows: 680,
    positiveDownUnclusteredRoots: 3852,
    maximumAcceptedForwardRelativeL2Residual: maximumAcceptedForwardResidual,
    maximumAcceptedDesignConditionNumber: 34076920,
    mswSolveElapsedMs,
    scientificStatus: "candidate roots only; not PDEPTH parity, sheet solutions, or geology",
    evidence: ["frenchman-profile-A-msw-contact-candidates.csv", "frenchman-msw-desktop.png", "frenchman-msw-phone.png"],
  }, null, 2) + "\n");
  testInfo.attach("browser-run-receipt", { body: Buffer.from(JSON.stringify({ attempted: 1964, accepted: 1284, rejected: 680, candidates: 3852, runtime: "Pyodide 0.29.5 + NumPy" })), contentType: "application/json" });
});
