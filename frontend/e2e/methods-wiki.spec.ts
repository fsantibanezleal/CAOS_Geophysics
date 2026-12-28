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
    await expect(page).toHaveURL(/method=M13/);
    await page.reload();
    await expect(select).toHaveValue("M13");
    const search = wiki.getByRole("searchbox", { name: language === "es" ? "Buscar en la wiki" : "Search the wiki" });
    await search.fill("M07");
    await wiki.getByRole("button", { name: /^M07\./ }).click();
    await expect(select).toHaveValue("M07");
    await search.fill("no-such-method-xyz");
    await expect(wiki.getByText(language === "es" ? "No hay métodos coincidentes." : "No matching methods.")).toBeVisible();
  });
}
