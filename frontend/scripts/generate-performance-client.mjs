import { execFileSync } from 'node:child_process';
import { generate } from 'openapi-typescript-codegen';
import { mkdir, writeFile } from 'node:fs/promises';

const response = await fetch(`${process.env.CLIENT_SCHEMA_URL ?? 'http://localhost:3141/api/schema/'}`);
if (!response.ok) throw new Error(`Schema request failed: ${response.status}`);
const schema = await response.json();
const paths = [
  '/api/structure/bootstrap/',
  '/api/answers/me/',
  '/api/ideologies/affinities/',
  '/api/affinities/discovery/',
];
schema.paths = Object.fromEntries(
  paths.map(path => {
    if (!schema.paths[path]) throw new Error(`Missing endpoint: ${path}`);
    return [path, schema.paths[path]];
  }),
);
const required = new Set();
function collect(value) {
  if (Array.isArray(value)) return value.forEach(collect);
  if (!value || typeof value !== 'object') return;
  if (value.$ref) {
    const name = value.$ref.split('/').at(-1);
    if (!required.has(name)) {
      required.add(name);
      collect(schema.components.schemas[name]);
    }
  }
  Object.values(value).forEach(collect);
}
collect(schema.paths);
schema.components.schemas = Object.fromEntries(
  Object.entries(schema.components.schemas).filter(([name]) => required.has(name)),
);
const output = 'src/lib/performance-client';
await generate({ input: schema, output, exportCore: false, useOptions: true });
await mkdir(`${output}/core`, { recursive: true });
for (const name of ['OpenAPI', 'CancelablePromise', 'request']) {
  await writeFile(`${output}/core/${name}.ts`, `export * from '@/lib/client/core/${name}';\n`);
}

execFileSync(process.execPath, ['node_modules/prettier/bin/prettier.cjs', '--write', output], { stdio: 'inherit' });
