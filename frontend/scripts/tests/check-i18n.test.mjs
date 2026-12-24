import assert from 'node:assert/strict';
import { mkdtemp, readFile, rm, mkdir, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { checkI18n } from '../check-i18n.mjs';

async function writeJson(filePath, value) {
  await writeFile(filePath, `${JSON.stringify(value, null, 2)}\n`, 'utf8');
}

async function createFixture(
  testContext,
  english,
  spanish,
  fixtureFiles = { '01-example.json': [{ fields: { id: 1 } }] },
) {
  const root = await mkdtemp(path.join(tmpdir(), 'ideological-atlas-i18n-'));
  const messagesDirectory = path.join(root, 'frontend', 'messages');
  const fixturesDirectory = path.join(root, 'content', 'fixtures');
  await mkdir(messagesDirectory, { recursive: true });
  await mkdir(fixturesDirectory, { recursive: true });
  await writeJson(path.join(messagesDirectory, 'en.json'), english);
  await writeJson(path.join(messagesDirectory, 'es.json'), spanish);
  for (const [fileName, value] of Object.entries(fixtureFiles)) {
    await writeJson(path.join(fixturesDirectory, fileName), value);
  }
  testContext.after(() => rm(root, { force: true, recursive: true }));
  return root;
}

function expectFailure(result, expectedMessage) {
  assert.notEqual(result.errors.length, 0);
  assert.match(result.errors.join('\n'), expectedMessage);
}

test('accepts matching nested objects and arrays', async t => {
  const catalog = {
    Common: { cancel: 'Cancel', retry: 'Retry' },
    Terms: { responsible: { prohibitions_list: ['One', 'Two'] } },
  };
  const root = await createFixture(t, catalog, {
    Common: { cancel: 'Cancelar', retry: 'Reintentar' },
    Terms: { responsible: { prohibitions_list: ['Uno', 'Dos'] } },
  });

  const result = await checkI18n({ root });
  assert.deepEqual(result.errors, []);
});

test('reports missing and unexpected translation keys', async t => {
  const root = await createFixture(
    t,
    { Common: { cancel: 'Cancel', retry: 'Retry' } },
    { Common: { cancel: 'Cancelar', extra: 'Extra' } },
  );

  const result = await checkI18n({ root });
  expectFailure(result, /missing keys.*Common\.retry/);
  expectFailure(result, /unexpected keys.*Common\.extra/);
});

test('reports a different key order', async t => {
  const root = await createFixture(
    t,
    { Common: { cancel: 'Cancel', retry: 'Retry' } },
    { Common: { retry: 'Reintentar', cancel: 'Cancelar' } },
  );

  const result = await checkI18n({ root });
  expectFailure(result, /keys are not in canonical order at: Common/);
});

test('fixes the non-canonical catalog order', async t => {
  const root = await createFixture(
    t,
    { Common: { cancel: 'Cancel', retry: 'Retry' } },
    { Common: { retry: 'Reintentar', cancel: 'Cancelar' } },
  );

  const result = await checkI18n({ root, fix: true });
  assert.deepEqual(result.errors, []);
  const spanish = JSON.parse(await readFile(path.join(root, 'frontend/messages/es.json'), 'utf8'));
  assert.deepEqual(Object.keys(spanish.Common), ['cancel', 'retry']);
});

test('rejects mismatched array shapes and non-string values', async t => {
  const root = await createFixture(t, { Terms: { items: ['One', 'Two'] } }, { Terms: { items: ['Uno'], count: 2 } });

  const result = await checkI18n({ root });
  expectFailure(result, /object\/value mismatches|missing keys/);
  expectFailure(result, /translation values must be strings.*Terms\.count/);
});

test('reports incomplete and incorrectly ordered fixture translations', async t => {
  const root = await createFixture(
    t,
    { Common: { cancel: 'Cancel' } },
    { Common: { cancel: 'Cancelar' } },
    {
      '01-example.json': [{ fields: { name_es: 'Nombre', name_en: 'Name' } }],
      '02-example.json': [{ fields: { description_en: 'Description' } }],
    },
  );

  const result = await checkI18n({ root });
  expectFailure(result, /localized fields must be adjacent and ordered en then es/);
  expectFailure(result, /must have both description_en and description_es/);
});

test('preserves documentary quotes in their original language', async t => {
  const catalog = { Common: { cancel: 'Cancel' } };
  const root = await createFixture(t, catalog, catalog, {
    '14_position_justifications.json': [{ evidence_quote_es: 'Texto literal de la fuente.' }],
  });
  const result = await checkI18n({ root });
  assert.deepEqual(result.errors, []);
});

test('rejects guillemets and semicolons in public texts', async t => {
  const root = await createFixture(
    t,
    { Common: { cancel: 'Cancel', styled: "<b style='color: red; margin: 0'>Hi</b>" } },
    { Common: { cancel: 'Pulsa «Cancelar»', styled: "<b style='color: red; margin: 0'>Hola</b>" } },
    {
      '01-example.json': [{ fields: { name_en: 'One; two', name_es: 'Uno, dos', source_url: 'https://a.b/?a=1;b=2' } }],
    },
  );

  const result = await checkI18n({ root });
  expectFailure(result, /es\.json: use "quotes" and no semicolons at: Common\.cancel$/m);
  expectFailure(result, /fields\.name_en: use "quotes" and no semicolons/);
});

test('fixes fixture translation order', async t => {
  const root = await createFixture(
    t,
    { Common: { cancel: 'Cancel' } },
    { Common: { cancel: 'Cancelar' } },
    {
      '01-example.json': [
        {
          fields: {
            name_es: 'Nombre',
            name_en: 'Name',
            wikipedia_urls: { es: 'es-url', en: 'en-url' },
          },
        },
      ],
    },
  );

  const result = await checkI18n({ root, fix: true });
  assert.deepEqual(result.errors, []);
  const fixture = JSON.parse(await readFile(path.join(root, 'content/fixtures/01-example.json'), 'utf8'));
  assert.deepEqual(Object.keys(fixture[0].fields), ['name_en', 'name_es', 'wikipedia_urls']);
  assert.deepEqual(Object.keys(fixture[0].fields.wikipedia_urls), ['en', 'es']);
});
