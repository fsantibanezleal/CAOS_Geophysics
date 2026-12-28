import { expect, test } from "@playwright/test";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";

const ledger = JSON.parse(readFileSync("../data/source-ledger.json", "utf8"));
const source = ledger.sources.find((item: { source_id: string }) => item.source_id === "simpeg-gravity");

for (const lang of ["en", "es"] as const) {
  test("local source identity in " + lang, async ({ page }) => {
    await page.addInitScript(l => localStorage.setItem("caos.lang", l), lang);
    await page.goto("/introduction");
    await page.getByRole("tab", { name: lang === "es" ? "Fuentes de datos" : "Data sources" }).click();
    const row = page.locator('[data-source-id="simpeg-gravity"]');
    await row.getByText(lang === "es" ? "Verificar un original local" : "Verify a local original").click();
    const file = row.locator('input[type="file"]');
    const requests: string[] = [];
    page.on("request", req => { if (req.method() !== "GET") requests.push(req.url()); });
    const originalPath = process.env.GEOPHYSICS_TEST_SOURCE_FILE;
    if (originalPath) {
      const original = readFileSync(originalPath);
      expect(createHash("sha256").update(original).digest("hex")).toBe(source.sha256);
      await file.setInputFiles({ name: "gravity.tar.gz", mimeType: "application/gzip", buffer: original });
      await expect(row.getByRole("status")).toContainText(lang === "es" ? "coinciden" : "match the pinned source");
    }
    await file.setInputFiles({ name: "wrong.bin", mimeType: "application/octet-stream", buffer: Buffer.from("wrong") });
    await expect(row.getByRole("status")).toContainText(lang === "es" ? "tamaño difiere" : "size differs");
    const wrong = Buffer.alloc(source.expected_bytes);
    expect(createHash("sha256").update(wrong).digest("hex")).not.toBe(source.sha256);
    await file.setInputFiles({ name: "wrong-size-matched.bin", mimeType: "application/octet-stream", buffer: wrong });
    await expect(row.getByRole("status")).toContainText("SHA-256");
    expect(requests).toEqual([]);
  });
}
