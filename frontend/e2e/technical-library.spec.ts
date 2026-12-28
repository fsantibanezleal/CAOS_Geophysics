import { expect, test } from "@playwright/test";
import { readdirSync } from "node:fs";
import { resolve } from "node:path";

const root = resolve("../docs");
const directories = ["guides", "data-contract", "architecture", "es/guides"];
const paths = directories.flatMap(dir => readdirSync(resolve(root, dir), { withFileTypes: true })
  .filter(entry => entry.isFile() && entry.name.endsWith(".md"))
  .map(entry => "docs/" + dir + "/" + entry.name));

for (const lang of ["en", "es"] as const) {
  test("technical references load in " + lang, async ({ page }) => {
    await page.addInitScript(l => localStorage.setItem("caos.lang", l), lang);
    await page.goto("/methodology");
    const library = page.getByRole("region", { name: lang === "es" ? "Referencia técnica" : "Technical reference" });
    const select = library.getByRole("combobox");
    for (const path of paths) {
      await select.selectOption(path);
      await expect(library.locator("article")).toHaveAttribute("data-document-path", path);
      await expect(library.getByRole("alert")).toHaveCount(0);
    }
    await page.reload();
    await expect(library.locator("article")).toHaveAttribute("data-document-path", paths.at(-1)!);
  });
}
