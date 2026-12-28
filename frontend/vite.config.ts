import react from '@vitejs/plugin-react';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  base: '/',
  server: { fs: { allow: [fileURLToPath(new URL('..', import.meta.url))] } },
  cacheDir: process.env.CAOS_VITE_CACHE_DIR ?? 'node_modules/.vite',
  publicDir: process.env.CAOS_VITE_PUBLIC_DIR ?? 'public', // the template rebuilds public/data before each build
  worker: { format: 'es' }, // M12 lazily loads ONNX Runtime WASM inside its calculation worker.
  resolve: { dedupe: ['react', 'react-dom', 'react-router'] },
  build: { rollupOptions: { output: { manualChunks(id) {
    if (id.includes('/node_modules/three/')) return 'three';
    if (id.includes('/node_modules/@fasl-work/caos-app-shell/')) return 'shell';
    if (/\/node_modules\/(react|react-dom|react-router)\//.test(id)) return 'react';
  } } } },
  plugins: [react()],
  // M03's browser-side Pyodide setup times out when Vitest overlaps it with solver-heavy files.
  test: { environment: 'node', globals: true, maxWorkers: 1, exclude: ['e2e/**', 'node_modules/**'] },
});
