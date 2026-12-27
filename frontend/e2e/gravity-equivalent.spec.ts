import { expect, test } from "@playwright/test";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
const oracle=JSON.parse(readFileSync(resolve("src/api/gravity-equivalent-oracle.json"),"utf8")) as {stations:{id:string;x:number;y:number;z:number;value:number;sigma:number;partition:string}[]};

for(const lang of ["en","es"] as const) test(`user metric equivalent sources ${lang}`,async({page})=>{
  await page.addInitScript(l=>localStorage.setItem("caos-lang",l),lang);
  await page.goto("/app?instrument=gravity-equivalent");
  const csv=["station_id,easting_m,northing_m,upward_m,disturbance_mgal,sigma_mgal,partition,mask_reason",
    ...oracle.stations.map(s=>[s.id,s.x,s.y,s.z,s.value,s.sigma,s.partition,""] .join(","))].join("\n");
  await page.locator('input[type="file"]').setInputFiles({name:"metric.csv",mimeType:"text/csv",buffer:Buffer.from(csv)});
  await page.getByLabel(/Source and geometry references|Referencias de fuente y geometría/).fill("Authored control geometry");
  await page.getByLabel(/Continuation height|Altura de continuación/).fill("400");
  await page.getByRole("checkbox").check();
  await page.getByRole("button",{name:/Fit equivalent sources|Ajustar fuentes equivalentes/}).click();
  await expect(page.getByRole("img",{name:/Metric equivalent-source grid|Grilla métrica de fuentes equivalentes/})).toBeVisible();
  await page.getByLabel(/Grid quantity|Magnitud de grilla/).selectOption("sigma");
  await page.getByLabel(/Station|Estación/).selectOption("3");
  await page.getByTestId("gravity-grid-continuation").getByRole("spinbutton").fill("600");
  await page.getByRole("button",{name:/Continue grid|Continuar grilla/}).click();
  await page.getByLabel(/Easting \[m\]|Este \[m\]/).fill("250");
  await page.getByLabel(/Northing \[m\]|Norte \[m\]/).fill("250");
  await page.getByLabel(/Upward \[m\]|Altura \[m\]/).fill("600");
  await page.getByRole("button",{name:/Evaluate point|Evaluar punto/}).click();
  await expect(page.getByRole("status").filter({hasText:/mGal/})).toBeVisible();
  await page.getByLabel(/Upward \[m\]|Altura \[m\]/).fill("0");
  await page.getByRole("button",{name:/Evaluate point|Evaluar punto/}).click();
  await expect(page.getByRole("status").filter({hasText:/downward_continuation/})).toBeVisible();
  const download=page.waitForEvent("download");
  await page.getByRole("button",{name:/Export result|Exportar resultado/}).click();
  expect((await download).suggestedFilename()).toBe("gravity-equivalent-result.json");
});

test("spatial selection retains candidate and holdout diagnostics",async({page})=>{
  await page.goto("/app?instrument=gravity-equivalent");
  const csv=["station_id,easting_m,northing_m,upward_m,disturbance_mgal,sigma_mgal,partition,mask_reason",
    ...Array.from({length:144},(_,i)=>[i,(i%12)*100,Math.floor(i/12)*100,100,
      Math.sin((i%12)/3)+Math.cos(Math.floor(i/12)/4),0.1,i%17===0?"holdout":"train",""].join(","))].join("\n");
  await page.locator('input[type="file"]').setInputFiles({name:"spatial.csv",mimeType:"text/csv",buffer:Buffer.from(csv)});
  await page.getByLabel(/Source and geometry references/).fill("Authored spatial control");
  await page.getByLabel(/Source depth/).fill("160");
  await page.getByRole("checkbox",{name:/Select depth and damping/}).check();
  await page.getByLabel(/Candidate depths/).fill("100,160");
  await page.getByLabel(/Candidate dampings/).fill("0.01");
  await page.getByLabel(/Blocks per axis/).fill("8");
  await page.getByLabel(/Minimum covered fraction/).fill("0.1");
  await page.getByRole("checkbox",{name:/Coordinates are metric/}).check();
  await page.getByRole("button",{name:/Fit equivalent sources/}).click();
  await expect(page.getByRole("heading",{name:"Spatial candidate scores"})).toBeVisible();
  await expect(page.getByRole("img",{name:"Metric equivalent-source grid"})).toBeVisible();
});

test("supplied covariance propagates to browser uncertainty",async({page})=>{
  await page.goto("/app?instrument=gravity-equivalent");
  const stations=oracle.stations;
  const csv=["station_id,easting_m,northing_m,upward_m,disturbance_mgal,sigma_mgal,partition,mask_reason",
    ...stations.map(s=>[s.id,s.x,s.y,s.z,s.value,s.sigma,s.partition,""] .join(","))].join("\n");
  const covariance={stationIds:stations.map(s=>s.id),citation:"Authored correlated control",
    matrix:stations.map((a,i)=>stations.map((b,j)=>a.sigma*b.sigma*(i===j?1:0.3)))};
  await page.locator('input[type="file"]').nth(0).setInputFiles({name:"stations.csv",mimeType:"text/csv",buffer:Buffer.from(csv)});
  await page.getByLabel(/Source and geometry references/).fill("Authored geometry");
  await page.getByLabel(/Error model/).selectOption("covariance");
  await page.getByLabel(/Covariance JSON/).setInputFiles({name:"covariance.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify(covariance))});
  await page.getByLabel(/Continuation height/).fill("400");
  await page.getByRole("checkbox",{name:/Coordinates are metric/}).check();
  await page.getByRole("button",{name:/Fit equivalent sources/}).click();
  await expect(page.getByRole("img",{name:"Metric equivalent-source grid"})).toBeVisible();
  await page.getByLabel(/Grid quantity/).selectOption("sigma");
});
