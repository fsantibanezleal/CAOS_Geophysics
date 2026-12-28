import { expect, test } from "@playwright/test";
import { readFileSync } from "node:fs";
const coverage = JSON.parse(readFileSync(new URL("../../docs/validation/source-content-coverage.json", import.meta.url), "utf8")) as { notebooks: { en: string; es: string }[] };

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
    const library = page.getByRole("region", { name: language === "es" ? "Biblioteca de cuadernos" : "Notebook library" });
    const lesson = library.getByRole("combobox", { name: language === "es" ? "Cuaderno" : "Notebook" });
    await expect(library.locator("pre code").first()).toBeVisible({ timeout: 20_000 });
    await library.getByRole("searchbox").fill("M09");
    await expect(lesson.locator("option")).not.toHaveCount(0);
    await lesson.selectOption({ index: 1 });
    await expect(library.locator("article")).toHaveAttribute("data-notebook-path", /notebooks\/(en|es)\/.+\.ipynb$/);
    await expect(library.getByRole("alert")).toHaveCount(0);
    await expect(library.locator("pre code").first()).toBeVisible({ timeout: 20_000 });
    await expect(library.getByRole("alert")).toHaveCount(0);
    await expect(page).toHaveURL(/lesson=/);
    const selectedPath = await library.locator("article").getAttribute("data-notebook-path");
    await page.reload();
    await expect(library.locator("article")).toHaveAttribute("data-notebook-path", selectedPath!);
  });
}
for (const language of ["en", "es"] as const) {
  test(`every committed notebook opens in ${language}`, async ({ page }) => {
    await page.addInitScript(lang => localStorage.setItem("caos.lang", lang), language);
    await page.goto("/methodology");
    const library = page.getByRole("region", { name: language === "es" ? "Biblioteca de cuadernos" : "Notebook library" });
    const lesson = library.getByRole("combobox", { name: language === "es" ? "Cuaderno" : "Notebook" });
    for (const entry of coverage.notebooks) {
      await lesson.selectOption(entry.en);
      await expect(library.locator("article")).toHaveAttribute("data-notebook-path", language === "es" ? entry.es : entry.en);
      await expect(library.getByRole("alert")).toHaveCount(0);
    }
  });
}
