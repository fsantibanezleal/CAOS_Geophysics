import { expect, test } from "@playwright/test";
import { MAGNETIC_CORRECTION_COLUMNS } from "../src/api/magnetic-field-correction";

test("reference corrections create a local magnetic QC handoff",async({page})=>{
  await page.goto("/app?instrument=magnetic-local");
  await page.getByText("Calculate corrections from reference channels").click();
  const csv=[MAGNETIC_CORRECTION_COLUMNS.join(","),"10,20,L1,flight,100,1,50020,50003,50000,49980,1,2,2,4"].join("\n");
  await page.getByLabel("Correction CSV").setInputFiles({name:"reference.csv",mimeType:"text/csv",buffer:Buffer.from(csv)});
  await page.getByLabel("Base and main-field model references").fill("Aligned control");
  await page.getByLabel("The supplied channel errors are independent standard deviations.").check();
  await page.getByRole("button",{name:"Calculate magnetic corrections"}).click();
  await expect(page.getByRole("status")).toContainText("37.000");
  const download=page.waitForEvent("download");
  await page.getByRole("button",{name:"Export correction receipt"}).click();
  expect((await download).suggestedFilename()).toBe("magnetic-field-correction.json");
  await page.getByRole("button",{name:"Use corrected lines for QC"}).click();
  await expect(page.getByText("corrected-magnetic-lines.csv")).toBeVisible();
});
