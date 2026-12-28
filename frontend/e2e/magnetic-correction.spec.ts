import { expect, test } from "@playwright/test";
import { MAGNETIC_CORRECTION_COLUMNS } from "../src/api/magnetic-field-correction";

test("user magnetic grid comparison runs locally and exports differences",async({page})=>{
  test.setTimeout(180000);
  await page.goto("/app?instrument=magnetic-local");
  const rows=["easting,northing,value,line_id,line_role,sensor_height_m,sample_order"];
  for(let line=0;line<5;line++)for(let sample=0;sample<9;sample++){
    const x=line*100,y=sample*12.5;
    rows.push([x,y,50000+0.3*x-0.15*y,`F${line}`,"flight",120,sample].join(","));
  }
  await page.getByLabel("Local CSV file").setInputFiles({name:"plane.csv",mimeType:"text/csv",buffer:Buffer.from(rows.join("\n"))});
  for(const [label,value] of Object.entries({
    "Citation / provider":"Authored analytic control","Rights decision":"Local test",
    "Known processing and unknowns":"Analytic plane","Measured quantity":"total-field anomaly",
    "Sensor-height reference":"above ground","Projected coordinate reference system":"local metric control"
  }))await page.getByLabel(label).fill(value);
  await page.getByLabel("Coordinates are projected metres").check();
  await page.getByLabel("Grid spacing [m]").fill("12.5");
  await page.getByRole("button",{name:"Run locally in this browser"}).click();
  await expect(page.getByRole("heading",{name:"Compare a reference grid"})).toBeVisible({timeout:150000});
  const gxf="#POINTS\n5\n#ROWS\n3\n#XORIGIN\n0\n#YORIGIN\n0\n#PTSEPARATION\n100\n#RWSEPARATION\n50\n#TRANSFORM\n1,0,\"nT\"\n#GRID\n"+
    Array.from({length:3},(_,j)=>Array.from({length:5},(_,i)=>50000+30*i-7.5*j).join(" ")).join("\n");
  await page.getByLabel("GXF").setInputFiles({name:"reference.gxf",mimeType:"text/plain",buffer:Buffer.from(gxf)});
  await page.getByLabel("Same quantity, CRS, height reference and nT units confirmed").check();
  await page.getByRole("button",{name:"Compare grids"}).click();
  await expect(page.getByRole("img",{name:"Local minus reference difference, north up"})).toBeVisible();
  const pending=page.waitForEvent("download");
  await page.getByRole("button",{name:"Export comparison"}).click();
  const download=await pending,stream=await download.createReadStream(),chunks:Buffer[]=[];
  for await(const chunk of stream)chunks.push(Buffer.from(chunk));
  const receipt=JSON.parse(Buffer.concat(chunks).toString());
  expect(receipt.compared).toBeGreaterThan(0);
  expect(receipt.rmse).toBeLessThan(1e-7);
  expect(receipt.gridSha256).toMatch(/^[a-f0-9]{64}$/);
  // A changed scientific parameter must not leave the previous grid visible.
  await page.getByLabel("Grid spacing [m]").fill("25");
  await expect(page.getByRole("heading",{name:"Compare a reference grid"})).toHaveCount(0);
  await expect(page.getByRole("button",{name:"Run locally in this browser"})).toBeEnabled();
});

test("reference corrections create a local magnetic QC handoff",async({page})=>{
  await page.goto("/app?instrument=magnetic-local");
  await page.getByText("Calculate corrections from reference channels").click();
  const csv=[MAGNETIC_CORRECTION_COLUMNS.join(","),"10,20,L1,flight,100,1,50020,50003,50000,49980,1,2,2,4"].join("\n");
  await page.getByLabel("Correction CSV").setInputFiles({name:"reference.csv",mimeType:"text/csv",buffer:Buffer.from(csv)});
  await page.getByLabel("Base and main-field model references").fill("Aligned control");
  await page.getByLabel("Input processing state").selectOption("compensated");
  await page.getByLabel("Reference channels are aligned to each observation in time and location.").check();
  await page.getByLabel("Within each row, the supplied channel errors are independent standard deviations.").check();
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
  await page.getByLabel("Input processing state").selectOption("compensated");
  await page.getByLabel("Reference channels are aligned to each observation in time and location.").check();
  await page.getByLabel("Within each row, the supplied channel errors are independent standard deviations.").check();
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
