import { test, expect } from "@playwright/test";

test("Amargosa provider comparison switches measured grid and residual layers",async({page})=>{
  await page.goto("/experiments");
  await page.getByRole("tab",{name:"What evidence does each method show?"}).click();
  await page.getByRole("tab",{name:"Amargosa aeromagnetics",exact:true}).click();
  await expect(page.getByRole("heading",{name:"USGS grid comparison"})).toBeVisible();
  await expect(page.getByRole("img",{name:"Provider grid comparison map"})).toBeVisible();
  await expect(page.getByText("23.33 nT",{exact:true})).toBeVisible();
  await page.getByRole("button",{name:"Provider field"}).click();
  await expect(page.getByRole("button",{name:"Provider field"})).toHaveAttribute("aria-pressed","true");
  await page.getByRole("button",{name:"Local minus provider"}).click();
  await expect(page.getByRole("button",{name:"Local minus provider"})).toHaveAttribute("aria-pressed","true");
});
