import { build } from 'esbuild';
import { cp, mkdir } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';

const local = (path) => new URL(path, import.meta.url);
await mkdir(local('dist'), { recursive: true });
await Promise.all(['index.html', 'dashboard.css', 'market-data.html'].map(asset => cp(local(asset), local('dist/' + asset))));
await build({
  absWorkingDir: fileURLToPath(local('.')),
  entryPoints: { dashboard: 'src/dashboard.ts', 'market-data': 'src/market-data.ts' },
  bundle: true,
  minify: true,
  target: 'es2022',
  format: 'esm',
  outdir: 'dist',
});
await build({
  absWorkingDir: fileURLToPath(local('.')),
  entryPoints: ['src/api.ts', 'src/safety.ts'],
  bundle: true,
  platform: 'node',
  format: 'esm',
  outdir: 'test-dist',
});
