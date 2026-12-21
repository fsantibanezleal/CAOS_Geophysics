import { mkdirSync, existsSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { isAbsolute, relative, resolve } from 'node:path';
import { chromium } from '@playwright/test';

const repo = resolve(import.meta.dirname, '../..');
const base = process.env.FRENCHMAN_QA_BASE_URL ?? 'http://127.0.0.1:4173';
const output = process.env.FRENCHMAN_QA_OUTPUT;
if (!output || !isAbsolute(output)) throw new Error('Set FRENCHMAN_QA_OUTPUT to a new absolute directory outside the repository.');
const resolvedOutput = resolve(output);
const rel = relative(repo, resolvedOutput);
if (rel === '' || (!rel.startsWith('..') && !isAbsolute(rel))) throw new Error('Screenshot and download output must stay outside the repository.');
if (existsSync(resolvedOutput)) throw new Error(`Refusing to overwrite QA output directory: ${resolvedOutput}`);
mkdirSync(resolvedOutput, { recursive: true });

const browser = await chromium.launch({ headless: true });
const failures = [];
const result = { base, output: resolvedOutput, desktop: {}, spanishMobile: {}, failures };
try {
  const desktop = await browser.newPage({ viewport: { width: 1440, height: 1000 }, reducedMotion: 'no-preference' });
  desktop.on('pageerror', error => failures.push(`desktop pageerror: ${error.message}`));
  desktop.on('console', message => { if (message.type() === 'error') failures.push(`desktop console: ${message.text()}`); });
  await desktop.goto(`${base}/app?instrument=frenchman-flat`, { waitUntil: 'domcontentloaded', timeout: 60_000 });
  try {
    await desktop.getByTestId('frenchman-selected-readout').waitFor({ state: 'visible', timeout: 120_000 });
  } catch (error) {
    const diagnostic = { url: desktop.url(), body: await desktop.locator('body').innerText(), failures };
    await desktop.screenshot({ path: resolve(resolvedOutput, 'frenchman-load-failure.png'), fullPage: true });
    writeFileSync(resolve(resolvedOutput, 'load-failure.json'), `${JSON.stringify(diagnostic, null, 2)}\n`, 'utf8');
    throw error;
  }
  await desktop.locator('.processing-controls select').nth(0).selectOption('C');
  await desktop.getByTestId('frenchman-selected-readout').filter({ hasText: 'C ·' }).waitFor({ timeout: 120_000 });
  await desktop.locator('.processing-controls select').nth(1).selectOption('closure');
  const slider = desktop.locator('input[type="range"]');
  await slider.fill('123');
  await desktop.getByTestId('frenchman-selected-readout').filter({ hasText: 'source line' }).waitFor();
  const currentText = await desktop.getByTestId('frenchman-selected-readout').innerText();
  const fullProfile = await desktop.locator('input[type="range"]').getAttribute('max');
  const resource = await desktop.evaluate(() => performance.getEntriesByType('resource')
    .filter(entry => entry.name.includes('/data/field/frenchman-flat/profiles/C.csv.gz'))
    .map(entry => ({ name: new URL(entry.name).pathname, duration_ms: entry.duration,
      transfer_bytes: entry.transferSize, encoded_bytes: entry.encodedBodySize, decoded_bytes: entry.decodedBodySize }))
    .at(-1) ?? null);
  result.desktop = { profile: 'C', expected_rows: Number(fullProfile) + 1, selected_sample_readout: currentText,
    resource_timing: resource, viewport: { width: 1440, height: 1000 } };
  await desktop.screenshot({ path: resolve(resolvedOutput, 'frenchman-flat-desktop-en-light.png'), fullPage: true, animations: 'disabled' });
  const downloadWait = desktop.waitForEvent('download', { timeout: 30_000 });
  await desktop.getByRole('button', { name: 'Download full selected profile CSV' }).click();
  const download = await downloadWait;
  const csvPath = resolve(resolvedOutput, 'Frenchman-Flat-C-profile.csv');
  await download.saveAs(csvPath);
  const csv = readFileSync(csvPath, 'utf8');
  const csvRows = csv.split(/\r?\n/).filter(Boolean);
  if (csvRows.length !== result.desktop.expected_rows + 1) throw new Error(`Downloaded profile has ${csvRows.length - 1} rows; expected ${result.desktop.expected_rows}.`);
  result.desktop.download = { name: download.suggestedFilename(), bytes: statSync(csvPath).size, rows: csvRows.length - 1 };
  await desktop.close();

  const phone = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1,
    reducedMotion: 'reduce', locale: 'es-CL' });
  await phone.addInitScript(() => { localStorage.setItem('caos.lang', 'es'); localStorage.setItem('caos.theme', 'dark'); });
  phone.on('pageerror', error => failures.push(`phone pageerror: ${error.message}`));
  phone.on('console', message => { if (message.type() === 'error') failures.push(`phone console: ${message.text()}`); });
  await phone.goto(`${base}/app?instrument=frenchman-flat`, { waitUntil: 'networkidle', timeout: 120_000 });
  await phone.getByTestId('frenchman-selected-readout').waitFor({ state: 'visible', timeout: 120_000 });
  await phone.getByTestId('frenchman-survey-map').waitFor({ state: 'visible' });
  const phoneText = await phone.locator('[data-testid="frenchman-flat-workbench"]').innerText();
  if (!phoneText.includes('DATOS DE CAMPO USGS') || !phoneText.includes('altura del sensor')) throw new Error('Spanish phone case did not render expected Spanish content.');
  if (phoneText.includes('This map path uses') || phoneText.includes('Each profile CSV retains')) throw new Error('Spanish phone case contains untranslated source metadata.');
  const phoneOverflow = await phone.evaluate(() => ({ viewport: document.documentElement.clientWidth,
    document: document.documentElement.scrollWidth, body: document.body.scrollWidth }));
  result.spanishMobile = { viewport: { width: 390, height: 844 }, overflow: phoneOverflow,
    reduced_motion: await phone.evaluate(() => matchMedia('(prefers-reduced-motion: reduce)').matches) };
  await phone.screenshot({ path: resolve(resolvedOutput, 'frenchman-flat-mobile-es-dark.png'), fullPage: true, animations: 'disabled' });
  await phone.close();

  if (failures.length) throw new Error(failures.join('\n'));
  if (phoneOverflow.document > phoneOverflow.viewport || phoneOverflow.body > phoneOverflow.viewport) {
    throw new Error(`Mobile horizontal overflow: ${JSON.stringify(phoneOverflow)}`);
  }
  writeFileSync(resolve(resolvedOutput, 'report.json'), `${JSON.stringify(result, null, 2)}\n`, 'utf8');
  process.stdout.write(`${JSON.stringify(result, null, 2)}\n`);
} finally {
  await browser.close();
}
