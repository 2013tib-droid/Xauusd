import { build } from 'esbuild';
import { cp, mkdir } from 'node:fs/promises';

const local = (path) => new URL(path, import.meta.url);
await mkdir(local('dist'), { recursive: true });
await Promise.all(['index.html', 'dashboard.css'].map(asset => cp(local(asset), local('dist/' + asset))));
await build({
  absWorkingDir: new URL('.', import.meta.url).pathname,
  entryPoints: { dashboard: 'src/dashboard.ts' },
  bundle: true,
  minify: true,
  target: 'es2022',
  format: 'esm',
  outdir: 'dist',
});
await build({
  absWorkingDir: new URL('.', import.meta.url).pathname,
  entryPoints: ['src/api.ts', 'src/safety.ts'],
  bundle: true,
  platform: 'node',
  format: 'esm',
  outdir: 'test-dist',
});
