import { expect, test } from "@playwright/test";

for (const language of ["en", "es"] as const) {
  test(`methods wiki renders every chapter in ${language}`, async ({ page }) => {
    await page.addInitScript(lang => localStorage.setItem("caos.lang", lang), language);
    await page.goto("/methodology");
    const wiki = page.getByRole("region", { name: language === "es" ? "Wiki de métodos M01–M13" : "M01–M13 methods wiki" });
    const select = wiki.getByRole("combobox", { name: language === "es" ? "Método" : "Method" });
    await expect(select.locator("option")).toHaveCount(13);
    for (let i = 1; i <= 13; i++) {
      const id = "M" + String(i).padStart(2, "0");
      await select.selectOption(id);
      await expect(wiki.locator("article h2")).toContainText(id);
      await expect(wiki.locator("article h3").first()).toBeVisible();
    }
  });
}
