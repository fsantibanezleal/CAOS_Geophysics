import { expect, test } from "@playwright/test";

for (const lang of ["en", "es"] as const) {
  test("manuscript access in " + lang, async ({ page, request }) => {
    await page.addInitScript(l => localStorage.setItem("caos.lang", l), lang);
    await page.goto("/implementation");
    const library = page.getByRole("region", { name: lang === "es" ? "Informe técnico y manuscrito de investigación" : "Technical report and research manuscript" });
    await expect(library.locator("article")).toHaveCount(2);
    for (const link of await library.getByRole("link", { name: lang === "es" ? "Leer PDF" : "Read PDF" }).all()) {
      const url = await link.getAttribute("href");
      const response = await request.get(new URL(url!, page.url()).href);
      expect(response.ok()).toBeTruthy();
      expect((await response.body()).subarray(0, 4).toString()).toBe("%PDF");
    }
    await library.getByText(lang === "es" ? "Cobertura declarada" : "Declared coverage").first().click();
    await expect(library.getByText("M-1", { exact: true }).first()).toBeVisible();
  });
}
