/** Measure bounded M13 inference on the actual public held-out display traces. */
import { createHash } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import { dirname, isAbsolute, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawn } from 'node:child_process';
import { chromium } from '@playwright/test';
import { createServer } from 'vite';

const frontend = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const root = resolve(frontend, '..');
const index = process.argv.indexOf('--output');
if (index < 0 || !process.argv[index + 1] || !isAbsolute(process.argv[index + 1]))
  throw new Error('Pass --output <absolute new file outside the repository>');
const output = resolve(process.argv[index + 1]);
const rel = relative(root, output);
if (!rel || (!rel.startsWith('..') && !isAbsolute(rel)) || existsSync(output))
  throw new Error('Output must be a new file outside the repository');
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
async function startRssSampler(browser) {
  if (!process.env.GEOPHYSICS_PROFILE_PYTHON) return null;
  const cdp = await browser.newBrowserCDPSession();
  const { processInfo } = await cdp.send('SystemInfo.getProcessInfo');
  await cdp.detach();
  const rootProcess = processInfo.find(p => p.type === 'browser');
  if (!rootProcess) throw new Error('Chromium browser PID unavailable');
  const child = spawn(process.env.GEOPHYSICS_PROFILE_PYTHON,
    ['-B', resolve(root, 'scripts/sample_browser_rss.py'), '--pid', String(rootProcess.id)],
    { stdio: ['pipe', 'pipe', 'pipe'], windowsHide: true });
  let stdout = '', stderr = '';
  child.stdout.on('data', chunk => stdout += chunk);
  child.stderr.on('data', chunk => stderr += chunk);
  const completed = new Promise((resolveResult, reject) => {
    child.on('error', reject);
    child.on('close', code => {
      if (code !== 0) return reject(new Error(`RSS sampler failed (${code}): ${stderr}`));
      try { resolveResult(JSON.parse(stdout)); } catch (error) { reject(error); }
    });
  });
  // Attach a handler immediately even if the sampler fails before inference ends.
  completed.catch(() => {});
  return async () => { child.stdin.end(); return completed; };
}
const source = {};
for (const name of ['src/phase-picker.ts', 'src/phase-runtime.ts', 'scripts/benchmark-phase-browser.mjs'])
  source[name] = sha((await readFile(resolve(frontend, name), 'utf8')).replace(/\r\n/g, '\n'));
if (process.env.GEOPHYSICS_PROFILE_PYTHON)
  source['../scripts/sample_browser_rss.py'] = sha((await readFile(resolve(root, 'scripts/sample_browser_rss.py'), 'utf8')).replace(/\r\n/g, '\n'));
const server = await createServer({ root: frontend, configFile: resolve(frontend, 'vite.config.ts'),
  logLevel: 'error', server: { host: '127.0.0.1', port: 0, hmr: false } });
let browser;
try {
  await server.listen();
  const address = server.httpServer?.address();
  if (!address || typeof address === 'string') throw new Error('No local Vite port');
  browser = await chromium.launch({ headless: true,
    ...(process.env.GEOPHYSICS_CHROMIUM_EXECUTABLE ? { executablePath: process.env.GEOPHYSICS_CHROMIUM_EXECUTABLE } : {}) });
  const profiles = [];
  for (const profile of [
    { name: 'desktop', width: 1440, height: 900, cpuSlowdown: 1 },
    { name: 'phone-emulated', width: 390, height: 844, cpuSlowdown: 4 },
  ]) {
    const stopRss = await startRssSampler(browser);
    const context = await browser.newContext({ viewport: { width: profile.width, height: profile.height },
      ...(profile.name === 'phone-emulated' ? { isMobile: true, hasTouch: true, deviceScaleFactor: 2 } : {}) });
    try {
      const page = await context.newPage();
      const cdp = await context.newCDPSession(page);
      await cdp.send('Emulation.setCPUThrottlingRate', { rate: profile.cpuSlowdown });
      await page.goto(`http://127.0.0.1:${address.port}`, { waitUntil: 'domcontentloaded' });
      const result = await page.evaluate(async () => {
        const started = performance.now();
        const contract = await import('/src/phase-picker.ts');
        const runtime = await import('/src/phase-runtime.ts');
        const base = '/data/phase/stead/';
        const response = await fetch(base + 'manifest.json');
        if (!response.ok) throw new Error('Manifest unavailable');
        const manifestBytes = await response.arrayBuffer();
        if (await contract.sha256(manifestBytes) !== 'ef20c5466113ca283872e70b11954ca99f6ba5b30da5c3d0192b5dfd09673ca7')
          throw new Error('Manifest is not the frozen M13 display population');
        const manifest = contract.parsePhaseManifest(JSON.parse(new TextDecoder().decode(manifestBytes)));
        if (manifest.model.sha256 !== '4e5962ed0a9037e545991c218ae770ae7aff2c01f1e6a919c338705780ce5f4c')
          throw new Error('Model is not the frozen M13 artifact');
        const model = await contract.verifiedFetch(base + manifest.model.file, manifest.model.sha256);
        if (model.byteLength !== manifest.model.bytes) throw new Error('Model size differs');
        const session = await runtime.createPhaseSession(model);
        const startupMs = performance.now() - started;
        const records = [];
        const heap = () => performance.memory?.usedJSHeapSize ?? null;
        const heapBefore = heap();
        try {
          for (const row of manifest.records) {
            if (row.status === 'qc-rejected') {
              if (row.waveform_file) throw new Error('Rejected record has waveform');
              continue;
            }
            const bytes = await contract.verifiedFetch(base + row.waveform_file, row.waveform_sha256);
            const trace = contract.parseNormalizedF32(bytes, row);
            const start = performance.now();
            const scores = await session.run(trace);
            records.push({ id: row.trace_id, inferenceMs: performance.now() - start,
              picks: scores.picks, heapBytes: heap() });
          }
        } finally { await session.release(); }
        if (records.length !== 23 || manifest.records.length !== 24) throw new Error('Population changed');
        return { manifestSha256: await contract.sha256(manifestBytes), modelSha256: manifest.model.sha256,
          modelBytes: manifest.model.bytes, startupMs, heapBefore, heapAfter: heap(), records,
          userAgent: navigator.userAgent };
      });
      const times = result.records.map(r => r.inferenceMs).sort((a,b) => a-b);
      profiles.push({ ...profile, ...result, inferenceMedianMs: times[Math.floor(times.length/2)],
        inferenceP95Ms: times[Math.ceil(times.length*0.95)-1], browserProcessRss: null });
    } finally {
      try {
        if (stopRss) {
          const rss = await stopRss();
          if (profiles.at(-1)?.name === profile.name) profiles.at(-1).browserProcessRss = rss;
        }
      } finally { await context.close(); }
    }
  }
  const report = { schema: 'geophysics.m13-browser-resource/v1', measuredAt: new Date().toISOString(),
    browser: browser.version(), source, profiles, limitations: [
      'Phone viewport and 4x CPU throttling are emulation on the same host, not a physical phone.',
      'Chromium performance.memory measures exposed JS heap, not WASM allocator capacity or total process RSS.',
      'Optional process-tree RSS sampling sums resident pages and may double-count shared pages. It includes the browser baseline and is not an exact high-water mark.',
      'Startup includes local Vite module loading, manifest/model fetch and session initialization; inference excludes fetch and rendering.',
      'Only the 23 curated QC-valid traces were inferred; one rejected trace was retained without inference. This is not population accuracy.' ] };
  await writeFile(output, JSON.stringify(report, null, 2) + '\n', { flag: 'wx' });
  process.stdout.write(JSON.stringify(profiles.map(p => ({ name: p.name, startupMs: p.startupMs,
    medianMs: p.inferenceMedianMs, p95Ms: p.inferenceP95Ms }))) + '\n');
} finally { await browser?.close(); await server.close(); }
