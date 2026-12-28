import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { chromium } from "@playwright/test";

const origin = process.env.SEGY_QC_ORIGIN;
assert(origin && /^http:\/\/127\.0\.0\.1:\d+$/.test(origin), "Set a loopback SEG-Y QC origin");
const fixtures = JSON.parse(await readFile(new URL("../src/test/fixtures/segy-rev1-qc.json", import.meta.url), "utf8"));
const fixture = fixtures.find(f => f.qc.sample_format_code === 5);
const browser = await chromium.launch({ headless: true });
try {
  for (const [lang, width] of [["en", 1440], ["es", 390]]) {
    const context = await browser.newContext({ viewport: { width, height: 850 } });
    const theme = width < 500 ? "dark" : "light";
    await context.addInitScript(({ lang, theme }) => {
      localStorage.setItem("caos.lang", lang);
      localStorage.setItem("caos.theme", theme);
    }, { lang, theme });
    const page = await context.newPage(), writes = [], errors = [];
    page.on("request", r => { if (r.method() !== "GET") writes.push(r.url()); });
    page.on("pageerror", e => errors.push(e.message));
    await page.goto(`${origin}/app?instrument=segy-qc`);
    if (width < 500) await page.getByRole("button", { name: "Controles SEG-Y" }).click();
    await page.locator('input[type="file"]').setInputFiles({ name: "control.sgy", mimeType: "application/octet-stream", buffer: Buffer.from(fixture.base64, "base64") });
    for (const [name, value] of Object.entries({ sha256: fixture.qc.source_sha256, sources: "2", receivers: "2", intervalUs: "1000", samples: "4", scalar: "-100" }))
      await page.locator(`input[name="${name}"]`).fill(value);
    await page.getByRole("button", { name: lang === "es" ? "Verificar e inspeccionar" : "Verify and inspect" }).click();
    await page.getByRole("heading", { name: lang === "es" ? "Inventario de trazas verificado" : "Verified trace inventory" }).waitFor();
    await page.getByLabel(lang === "es" ? "Índice de traza (desde cero)" : "Trace index (zero-based)").fill("3");
    await page.getByLabel(lang === "es" ? "Índice de muestra" : "Sample index").fill("2");
    const status = await page.locator("output[role=status]").innerText();
    assert(status.includes("-3") && status.includes("0.002 s"));
    assert.equal(await page.locator("canvas").count(), 2);
    await page.waitForFunction(theme => {
      if (document.documentElement.dataset.theme !== theme) return false;
      return [...document.querySelectorAll(".segy-qc-canvas")].every(canvas => {
        const probe = document.createElement("canvas").getContext("2d");
        probe.fillStyle = getComputedStyle(canvas).getPropertyValue("--color-accent").trim();
        probe.fillRect(0, 0, 1, 1);
        const accent = probe.getImageData(0, 0, 1, 1).data;
        const pixels = canvas.getContext("2d")?.getImageData(0, 0, canvas.width, canvas.height).data;
        if (!pixels) return false;
        for (let i = 0; i < pixels.length; i += 4)
          if (pixels[i] === accent[0] && pixels[i + 1] === accent[1] && pixels[i + 2] === accent[2]) return true;
        return false;
      });
    }, theme);
    if (width < 500) await page.getByRole("button", { name: "Controles SEG-Y" }).click();
    if (width < 500 && process.env.SEGY_QC_SCREENSHOT)
      await page.locator(".segy-qc-canvas").first().screenshot({ path: process.env.SEGY_QC_SCREENSHOT });
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    if (width < 500) await page.getByRole("button", { name: "Controles SEG-Y" }).click();
    assert.deepEqual(writes, []); assert.deepEqual(errors, []);
    await page.locator('input[name="sha256"]').fill("0".repeat(64));
    await page.getByRole("button", { name: lang === "es" ? "Verificar e inspeccionar" : "Verify and inspect" }).click();
    await page.getByRole("alert").waitFor();
    assert.equal(await page.locator("canvas").count(), 0);
    await context.close();
    process.stdout.write(`SEG-Y local ${lang} ${width}: passed\n`);
  }
} finally { await browser.close(); }
