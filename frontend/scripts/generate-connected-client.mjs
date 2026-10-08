import { generate } from 'openapi-typescript-codegen';
import { cp, mkdtemp, readdir, readFile, writeFile } from 'node:fs/promises';
import { ESLint } from 'eslint';
import { format, resolveConfig } from 'prettier';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const frontendRoot = fileURLToPath(new URL('../', import.meta.url));

const response = await fetch(process.env.CLIENT_SCHEMA_URL ?? 'http://localhost:3141/api/schema/');
if (!response.ok) throw new Error(`Schema request failed: ${response.status}`);
const schema = await response.json();
schema.paths = Object.fromEntries(
  Object.entries(schema.paths).filter(([, methods]) =>
    Object.values(methods).some(operation => operation.tags?.includes('connected')),
  ),
);
const required = new Set();
function collect(value) {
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
const output = await mkdtemp(join(tmpdir(), 'atlas-client-'));
await generate({ input: schema, output, exportCore: false, useOptions: true });
// Preserve the established authentication/request implementation and legacy consumers.
const generated = [];
for (const directory of ['models', 'services']) {
  for (const file of await readdir(join(output, directory))) {
    const destination = join(frontendRoot, 'src/lib/client', directory, file);
    await cp(join(output, directory, file), destination);
    generated.push(destination);
  }
}
const eslint = new ESLint({ cwd: frontendRoot, fix: true });
const results = await eslint.lintFiles(generated);
await ESLint.outputFixes(results);
if (results.some(result => result.errorCount)) throw new Error('Generated client failed lint validation');
for (const file of generated) {
  await writeFile(file, await format(await readFile(file, 'utf8'), { ...(await resolveConfig(file)), filepath: file }));
}
console.log('Regenerated connected catalogue client from local OpenAPI');
