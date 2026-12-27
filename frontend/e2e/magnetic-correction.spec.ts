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

test("IGRF correction evaluates a user position in the browser worker",async({page})=>{
  await page.goto("/app?instrument=magnetic-local");
  await page.getByText("Calculate corrections from reference channels").click();
  await page.getByLabel("Main-field source").selectOption("igrf");
  const csv=["easting,northing,line_id,line_role,sensor_height_m,sample_order,total_nt,base_nt,base_reference_nt,total_sigma_nt,base_sigma_nt,base_reference_sigma_nt,main_field_sigma_nt,latitude_deg,longitude_deg,ellipsoidal_height_km,decimal_year",
    "10,20,L1,flight,100,1,50000,50003,50000,1,2,2,4,0,0,0,2025"].join("\n");
  await page.getByLabel("Correction CSV").setInputFiles({name:"igrf.csv",mimeType:"text/csv",buffer:Buffer.from(csv)});
  await page.getByLabel("Base and main-field model references").fill("Aligned base control");
  await page.getByLabel("The supplied channel errors are independent standard deviations.").check();
  await page.getByRole("button",{name:"Calculate magnetic corrections"}).click();
  await expect(page.getByRole("status")).toContainText("corrected observations");
  await expect(page.getByText("Main field",{exact:true})).toBeVisible();
  const download=page.waitForEvent("download");
  await page.getByRole("button",{name:"Export correction receipt"}).click();
  const stream=await (await download).createReadStream();
  const chunks:Buffer[]=[];
  for await(const chunk of stream)chunks.push(Buffer.from(chunk));
  const receipt=JSON.parse(Buffer.concat(chunks).toString());
  expect(receipt.mainFieldModel.name).toBe("IGRF-14");
  expect(receipt.rows[0].main_field_nt).toBeCloseTo(Math.hypot(27456.62176276022,-1926.54858286548,-15997.35290436313),5);
});
