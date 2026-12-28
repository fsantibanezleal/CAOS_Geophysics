import { expect, test } from "@playwright/test";
import { canonical, m02Fixture } from "../src/test/fixtures/gravity-l2";
import { id } from "../src/test/fixtures/processing";

test("reopen and reject saved M02 ZIP in the online workbench without a solve", async ({ page }) => {
  const f = m02Fixture();
  const writes: string[] = [];
  const unexpected: string[] = [];
  const time = "2026-10-03T12:00:00Z";
  await page.route(/^http:\/\/127\.0\.0\.1:8930\/api\//, async route => {
    const req = route.request(), path = new URL(req.url()).pathname;
    if (req.method() !== "GET") writes.push(`${req.method()} ${path}`);
    const root = `/api/projects/${f.receipt.project_id}`, dataset = `${root}/datasets/${f.receipt.dataset_id}`;
    let value: unknown;
    if (path === "/api/auth/config") value = { mode: "local", registration_enabled: false, mail_flows_enabled: false };
    else if (path === "/api/auth/csrf") value = { csrf_token: "test-csrf" };
    else if (path === "/api/auth/me") value = { id: id(1), email: "qa@example.org", is_active: true, is_verified: true, is_superuser: false };
    else if (path === "/api/projects") value = { projects: [{ id: f.receipt.project_id, name: "M02 fixture", description: "Mocked browser control", created_at: time, updated_at: time }] };
    else if (path === `${root}/assets`) value = { assets: [] };
    else if (path === `${root}/datasets`) value = { datasets: [f.receipt] };
    else if (path === `${root}/jobs`) value = { jobs: [f.job] };
    else if (path === dataset) value = f.dataset;
    else if (path === `${dataset}/methods`) value = { dataset_id: f.receipt.dataset_id, methods: [], unavailable: [] };
    else if (path === `${root}/jobs/${f.job.job_id}/result`) return route.fulfill({ contentType: "application/json", body: canonical(f.result) });
    else { unexpected.push(path); return route.fulfill({ status: 404, json: { code: "not_found" } }); }
    return route.fulfill({ json: value });
  });
  await page.goto(`/app?project=${f.receipt.project_id}`);
  const section = page.getByRole("combobox", { name: "Control section", exact: true });
  await expect(section).toBeVisible({ timeout: 15_000 });
  await section.selectOption("open");
  await page.getByRole("combobox", { name: "Successful job for saved ZIP" }).selectOption(`l2:${f.job.job_id}`);
  const input = page.getByLabel("Open saved ZIP for selected job");
  await input.setInputFiles({ name: "saved.zip", mimeType: "application/zip", buffer: Buffer.from(await f.bundle.arrayBuffer()) });
  await expect(page.getByText(/Saved ZIP verified against this selected job/)).toBeVisible();
  await expect(page.getByTestId("gravity-l2-result")).toBeVisible();
  await input.setInputFiles({ name: "broken.zip", mimeType: "application/zip", buffer: Buffer.from("invalid saved archive bytes for rejection") });
  await expect(page.getByRole("alert").filter({ hasText: "Saved file rejected" })).toBeVisible();
  await expect(page.getByTestId("gravity-l2-result")).toBeVisible();
  expect(writes).toEqual([]);
  expect(unexpected).toEqual([]);
});
