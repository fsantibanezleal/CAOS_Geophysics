import { expect, test } from "@playwright/test";
import { resolve } from "node:path";

for (const lang of ["en","es"] as const) test(`native M01 transform receipt ${lang}`, async ({page}) => {
  const dir = process.env.GRAVITY_TRANSFORM_QA_BUNDLE;
  if (!dir) throw new Error("Set GRAVITY_TRANSFORM_QA_BUNDLE to a native M01 export directory outside Git.");
  await page.addInitScript(l => localStorage.setItem("caos-lang",l),lang);
  await page.goto("/app?instrument=gravity-transform");
  await page.locator('input[type="file"]').nth(0).setInputFiles(resolve(dir,"result.json"));
  await page.locator('input[type="file"]').nth(1).setInputFiles(resolve(dir,"receipt.json"));
  await page.getByRole("button",{name:/Verify and open|Verificar y abrir/}).click();
  await expect(page.getByRole("img",{name:/Masked equivalent-source grid|Grilla enmascarada de fuentes equivalentes/})).toBeVisible();
  await page.getByLabel(/Grid quantity|Magnitud de grilla/).selectOption("sigma");
  await page.getByLabel(/Continuation height|Altura de continuación/).selectOption("1");
  await page.getByLabel(/Station$|Estación$/).selectOption("3");
  await expect(page.getByText(/Holdout RMSE|RMSE retenido/)).toBeVisible();
  await page.getByLabel(/Easting \[m\]|Este \[m\]/).fill("0");
  await page.getByLabel(/Northing \[m\]|Norte \[m\]/).fill("0");
  await page.getByLabel(/Upward \[m\]|Altura \[m\]/).fill("1000");
  await page.getByRole("button",{name:/Calculate point|Calcular punto/}).click();
  await expect(page.getByRole("status").filter({hasText:/mGal/})).toBeVisible();
  await page.getByLabel(/Easting \[m\]|Este \[m\]/).fill("1000000");
  await page.getByRole("button",{name:/Calculate point|Calcular punto/}).click();
  await expect(page.getByRole("alert")).toBeVisible();
});

test("reject a modified native result before displaying a grid", async ({page}) => {
  const dir = process.env.GRAVITY_TRANSFORM_QA_BUNDLE;
  if (!dir) throw new Error("Set GRAVITY_TRANSFORM_QA_BUNDLE.");
  await page.goto("/app?instrument=gravity-transform");
  await page.locator('input[type="file"]').nth(0).setInputFiles({
    name:"result.json",mimeType:"application/json",buffer:Buffer.from('{"schema_version":"gravity-transform-result-1"}')
  });
  await page.locator('input[type="file"]').nth(1).setInputFiles(resolve(dir,"receipt.json"));
  await page.getByRole("button",{name:/Verify and open|Verificar y abrir/}).click();
  await expect(page.getByRole("alert")).toContainText(/hash or size differs/);
  await expect(page.getByRole("img",{name:/Masked equivalent-source grid/})).toHaveCount(0);
});
