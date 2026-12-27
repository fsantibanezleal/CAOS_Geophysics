import { expect, test } from "@playwright/test";
for(const lang of ["en","es"] as const) test(`USGS gravity repeats ${lang}`,async({page})=>{
  await page.addInitScript(l=>localStorage.setItem("caos-lang",l),lang);
  await page.goto("/app?instrument=usgs-gravity");
  await expect(page.getByRole("img",{name:/USGS repeat station map|Mapa de estaciones repetidas USGS/})).toBeVisible();
  await page.getByLabel(/Map quantity|Magnitud del mapa/).selectOption("sigma");
  await page.getByLabel(/Station and height group|Grupo de estación y altura/).selectOption("3");
  await page.getByLabel(/Measurement|Medición/).selectOption("1");
  await page.getByLabel(/Time series|Serie temporal/).selectOption("residual");
  await expect(page.getByText(/Weighted slope|Pendiente ponderada/)).toBeVisible();
  await expect(page.getByRole("img",{name:/Gravity repeat time series|Serie temporal de gravedad/})).toBeVisible();
});
