import { expect, test } from "@playwright/test";
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";

test("M04 previews the supplied acquisition and clears stale results", async ({ page }) => {
  const doc = JSON.parse(readFileSync(new URL("../../tests/fixtures/magnetic_survey/generated/requests/S2-A-linear_tmi_nT.json", import.meta.url), "utf8"));
  const { original_sha256: _hash, original_bytes: _bytes, ...source } = doc.source;
  const data = (v: { data: number[] }) => v.data;
  const prior = { ...doc.prior };
  for (const key of ["lower_si", "upper_si", "start_si", "reference_si", "lengths_m"]) prior[key] = data(prior[key]);
  const metadata = Buffer.from(JSON.stringify({ source, frame: { ...doc.frame, origin: data(doc.frame.origin) },
    inducing_field: doc.inducing_field, quantity: "linear_tmi_nT", timestamp_policy: "unavailable_declared",
    geometry_basis: "Authored S2 local ENU geometry", mesh: Object.fromEntries(Object.entries(doc.geometry.mesh).map(([k, v]) => [k, data(v as { data: number[] })])),
    partition: { block_width_m: data(doc.geometry.partition.block_width_m), buffer_m: doc.geometry.partition.buffer_m }, prior,
    noise: { basis: doc.noise.basis, citation: doc.noise.citation, cross_partition_dependence: doc.noise.cross_partition_dependence },
    policy: { resource_profile: doc.policy.resource_profile, optimizer_binding: doc.policy.optimizer_binding } }));
  const xyz = data(doc.geometry.receivers_m), values = data(doc.observations.values), sd = data(doc.noise.values);
  const lines = ["row_id,group_id,easting_m,northing_m,up_m,qc_reason,value_nT,sd_value_nT"];
  doc.acquisition.row_ids.forEach((id: string, i: number) => lines.push([id, doc.acquisition.group_ids[i],
    ...xyz.slice(3*i, 3*i+3), doc.geometry.qc_reason[i], values[i], sd[i]].join(",")));
  const table = Buffer.from(lines.join("\n") + "\n");
  await page.goto("/app?instrument=magnetic-survey-result");
  await page.getByText("Preview your M04 survey intake").click();
  await page.getByLabel("M04 intake metadata JSON").setInputFiles({ name: "metadata.json", mimeType: "application/json", buffer: metadata });
  await page.getByLabel("M04 acquisition CSV").setInputFiles({ name: "acquisition.csv", mimeType: "text/csv", buffer: table });
  await page.getByRole("button", { name: "Preview geometry" }).click();
  await expect(page.getByText("Preliminary geometry checks passed.")).toBeVisible({ timeout: 110000 });
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export preview receipt" }).click();
  const stream = await (await download).createReadStream();
  const chunks: Buffer[] = [];
  for await (const chunk of stream) chunks.push(Buffer.from(chunk));
  const receipt = JSON.parse(Buffer.concat(chunks).toString());
  expect(receipt.inputs.table_sha256).toBe(createHash("sha256").update(table).digest("hex"));
  expect(receipt.rows).toBe(288);
  expect(receipt.inversion_run).toBe(false);
  await page.getByLabel("M04 acquisition CSV").setInputFiles({ name: "bad.csv", mimeType: "text/csv", buffer: Buffer.from("bad\n") });
  await expect(page.getByText("Preliminary geometry checks passed.")).toHaveCount(0);
});
