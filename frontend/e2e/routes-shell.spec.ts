import { expect, test } from "@playwright/test";

const routes = ["/app", "/introduction", "/methodology", "/implementation", "/experiments", "/benchmark"];

for (const language of ["en", "es"] as const) {
  test(`six shared-shell routes and architecture · ${language}`, async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", error => errors.push(error.message));
    await page.addInitScript(lang => {
      localStorage.setItem("caos.lang", lang);
      localStorage.setItem("caos.theme", "light");
    }, language);
    const nav = page.getByRole("navigation", { name: "Inverse Earth Studio" });
    for (const path of routes) {
      await page.goto(path);
      await expect(nav.getByRole("link")).toHaveCount(6);
      await expect(nav.getByRole("link", { name: language === "es" ? "Introducción" : "Introduction" }))
        .toHaveAttribute("href", "/introduction");
      await expect(page.locator('[data-state="loading"]')).toHaveCount(0);
      expect(new URL(page.url()).pathname).toBe(path);
      expect(await page.locator("#root").innerText()).not.toBe("");
    }
    const tokens = await page.locator("html").evaluate(element => {
      const style = getComputedStyle(element);
      return ["--font-sans", "--font-mono", "--color-bg", "--color-fg"].map(key => style.getPropertyValue(key).trim());
    });
    expect(tokens.every(Boolean)).toBe(true);
    await page.getByRole("button", { name: language === "es" ? "Arquitectura / Cómo funciona" : "Architecture / How it works" }).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    expect(errors).toEqual([]);
  });
}
