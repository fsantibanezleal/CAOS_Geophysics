import { expect, test } from "@playwright/test";

test("original-input remount preserves loaded native history until explicit clear", async ({ page }) => {
  const owner = "11111111-1111-4111-8111-111111111111", project = "22222222-2222-4222-8222-222222222222";
  const job = "33333333-3333-4333-8333-333333333333", dataset = "44444444-4444-4444-8444-444444444444";
  const stamp = "2026-10-08T00:00:00Z", digest = "a".repeat(64);
  await page.route("**/api/**", async route => {
    const path = new URL(route.request().url()).pathname;
    if (!path.startsWith("/api/")) { await route.continue(); return; }
    const responses: Record<string, unknown> = {
      "/api/auth/config": { mode: "local", registration_enabled: false, mail_flows_enabled: false },
      "/api/auth/csrf": { csrf_token: "test" },
      "/api/auth/me": { id: owner, email: "test@example.org", is_active: true, is_verified: true, is_superuser: false },
      "/api/projects": { projects: [{ id: project, name: "Joint", description: "", created_at: stamp, updated_at: stamp }] },
      [`/api/projects/${project}/joint-results`]: { schema: "geophysics.joint-custody-history/v1", owner_id: owner, project_id: project,
        jobs: [{ job_id: job, owner_id: owner, project_id: project, dataset_id: dataset, dataset_sha256: digest,
          method_id: "joint.gravity-magnetic-native/v1", request_sha256: digest, state: "failed", cancel_requested: false,
          error_code: "worker_failure", index_available: false, result_sha256: null, result_bytes: null }] },
    };
    await route.fulfill({ status: Object.hasOwn(responses, path) ? 200 : 404, json: responses[path] ?? {} });
  });
  await page.goto("/e2e/fixtures/joint-workflow.html");
  const section = page.getByLabel("Joint control section", { exact: true });
  await expect(section).toBeVisible();
  await section.selectOption("history");
  await page.getByRole("button", { name: "Refresh literal native job history" }).click();
  await expect(page.getByLabel("Native job", { exact: true })).toHaveValue(job);
  await section.selectOption("originals");
  await expect(page.getByTestId("joint-native-input-panel")).toBeVisible();
  await section.selectOption("history");
  await expect(page.getByLabel("Native job", { exact: true })).toHaveValue(job);
  await expect(page.getByText("worker_failure")).toBeVisible();
  await page.getByRole("button", { name: "Clear private views, not server bytes" }).click();
  await expect(page.getByLabel("Native job", { exact: true })).toBeDisabled();
});
