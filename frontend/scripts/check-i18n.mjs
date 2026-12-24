#!/usr/bin/env node

import { readdir, readFile, rename, writeFile } from 'node:fs/promises';
import path from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';

const LANGUAGES = ['en', 'es'];
const CANONICAL_LANGUAGE = 'en';
const FIXTURES_DIRECTORY = 'content/fixtures';
const LOCALIZED_FIELD_PATTERN = /^(.*)_(en|es)$/;
const MAX_FIXTURE_ERRORS_PER_FILE = 20;
// House style: straight quotes, and commas or full stops instead of semicolons.
const UNWANTED_PUNCTUATION = /[«»]|;(?=\s)/;
const SCRIPT_DIRECTORY = path.dirname(fileURLToPath(import.meta.url));
const DEFAULT_ROOT = path.resolve(SCRIPT_DIRECTORY, '..', '..');

function isPlainObject(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function relativePath(root, target) {
  return path.relative(root, target) || '.';
}

function messagesPath(root, language) {
  return path.join(root, 'frontend', 'messages', `${language}.json`);
}

function fixturesPath(root, fileName) {
  return path.join(root, FIXTURES_DIRECTORY, fileName);
}

function childPath(parent, key, isArray) {
  if (isArray) return `${parent}[${key}]`;
  return parent ? `${parent}.${key}` : key;
}

async function loadCatalogs(root) {
  const catalogs = new Map();
  const errors = [];

  for (const language of LANGUAGES) {
    const filePath = messagesPath(root, language);
    try {
      const catalog = JSON.parse(await readFile(filePath, 'utf8'));
      if (!isPlainObject(catalog)) {
        errors.push(`${relativePath(root, filePath)}: root must be a JSON object`);
        continue;
      }
      catalogs.set(language, catalog);
    } catch (error) {
      errors.push(`${relativePath(root, filePath)}: cannot read JSON (${error.message})`);
    }
  }

  return { catalogs, errors };
}

async function loadFixtures(root) {
  const fixtures = [];
  const errors = [];
  const directory = path.join(root, FIXTURES_DIRECTORY);

  let fileNames;
  try {
    fileNames = (await readdir(directory)).filter(fileName => fileName.endsWith('.json')).sort();
  } catch (error) {
    return {
      fixtures,
      errors: [`${FIXTURES_DIRECTORY}: cannot read directory (${error.message})`],
    };
  }

  for (const fileName of fileNames) {
    const filePath = fixturesPath(root, fileName);
    try {
      const raw = await readFile(filePath, 'utf8');
      fixtures.push({ fileName, raw, value: JSON.parse(raw) });
    } catch (error) {
      errors.push(`${relativePath(root, filePath)}: cannot read JSON (${error.message})`);
    }
  }

  return { fixtures, errors };
}

function describeCatalog(
  value,
  prefix = '',
  state = {
    kinds: new Map(),
    orders: new Map(),
    nonStringValues: [],
    strings: [],
  },
) {
  if (Array.isArray(value)) {
    state.kinds.set(prefix, 'array');
    for (const [index, item] of value.entries()) {
      describeCatalog(item, childPath(prefix, index, true), state);
    }
    return state;
  }

  if (isPlainObject(value)) {
    state.kinds.set(prefix, 'object');
    const keys = Object.keys(value);
    state.orders.set(prefix, keys);
    for (const [key, item] of Object.entries(value)) {
      describeCatalog(item, childPath(prefix, key, false), state);
    }
    return state;
  }

  const kind = typeof value;
  state.kinds.set(prefix, kind);
  if (kind !== 'string') state.nonStringValues.push(prefix || '<root>');
  else state.strings.push([prefix, value]);
  return state;
}

function sameOrder(first, second) {
  return first.length === second.length && first.every((key, index) => key === second[index]);
}

function validateCatalog(root, language, catalog, canonicalDescription) {
  const errors = [];
  const description = describeCatalog(catalog);
  const filePath = relativePath(root, messagesPath(root, language));

  const missing = [...canonicalDescription.kinds.keys()].filter(key => !description.kinds.has(key)).sort();
  const unexpected = [...description.kinds.keys()].filter(key => !canonicalDescription.kinds.has(key)).sort();
  const mismatched = [...canonicalDescription.kinds]
    .filter(([key, kind]) => description.kinds.has(key) && description.kinds.get(key) !== kind)
    .map(([key]) => key)
    .sort();
  const unordered = [...canonicalDescription.orders]
    .filter(([key, keys]) => description.orders.has(key) && !sameOrder(keys, description.orders.get(key)))
    .map(([key]) => key || '<root>');

  if (language !== CANONICAL_LANGUAGE && missing.length > 0) {
    errors.push(`${filePath}: missing keys: ${missing.join(', ')}`);
  }
  if (language !== CANONICAL_LANGUAGE && unexpected.length > 0) {
    errors.push(`${filePath}: unexpected keys: ${unexpected.join(', ')}`);
  }
  if (language !== CANONICAL_LANGUAGE && mismatched.length > 0) {
    errors.push(`${filePath}: object/value mismatches: ${mismatched.join(', ')}`);
  }
  if (description.nonStringValues.length > 0) {
    errors.push(`${filePath}: translation values must be strings: ${description.nonStringValues.sort().join(', ')}`);
  }
  if (unordered.length > 0) {
    errors.push(`${filePath}: keys are not in canonical order at: ${unordered.join(', ')}`);
  }
  const mispunctuated = description.strings
    .filter(([, text]) => UNWANTED_PUNCTUATION.test(text.replace(/<[^>]*>/g, '')))
    .map(([key]) => key);
  if (mispunctuated.length > 0) {
    errors.push(`${filePath}: use "quotes" and no semicolons at: ${mispunctuated.join(', ')}`);
  }

  return { errors, description };
}

function reorderCatalog(canonical, catalog) {
  if (Array.isArray(canonical) && Array.isArray(catalog)) {
    return catalog.map((item, index) => (index < canonical.length ? reorderCatalog(canonical[index], item) : item));
  }

  if (isPlainObject(canonical) && isPlainObject(catalog)) {
    const orderedEntries = Object.keys(canonical)
      .filter(key => Object.hasOwn(catalog, key))
      .map(key => [key, reorderCatalog(canonical[key], catalog[key])]);
    const extraEntries = Object.entries(catalog).filter(([key]) => !Object.hasOwn(canonical, key));
    return Object.fromEntries([...orderedEntries, ...extraEntries]);
  }

  return catalog;
}

function fixtureLocation(fileName, prefix) {
  return `${path.join(FIXTURES_DIRECTORY, fileName)}:${prefix || '<root>'}`;
}

function localizedPairs(value) {
  const pairs = new Map();
  for (const key of Object.keys(value)) {
    const match = key.match(LOCALIZED_FIELD_PATTERN);
    if (!match) continue;
    const [, base, language] = match;
    // Documentary quotations retain the source language and must not be translated.
    if (base === 'evidence_quote') continue;
    const pair = pairs.get(base) ?? {};
    pair[language] = key;
    pairs.set(base, pair);
  }
  return pairs;
}

function addFixtureError(collector, error) {
  if (collector.errors.length < MAX_FIXTURE_ERRORS_PER_FILE) collector.errors.push(error);
  else collector.omitted += 1;
}

function validateFixtureNode(value, fileName, prefix, collector) {
  if (Array.isArray(value)) {
    value.forEach((item, index) => validateFixtureNode(item, fileName, childPath(prefix, index, true), collector));
    return;
  }
  if (!isPlainObject(value)) return;

  const keys = Object.keys(value);
  for (const [base, pair] of localizedPairs(value)) {
    const location = fixtureLocation(fileName, prefix);
    if (!pair.en || !pair.es) {
      addFixtureError(collector, `${location}: localized field '${base}' must have both ${base}_en and ${base}_es`);
      continue;
    }

    const enIndex = keys.indexOf(pair.en);
    const esIndex = keys.indexOf(pair.es);
    if (enIndex + 1 !== esIndex) {
      addFixtureError(
        collector,
        `${location}: localized fields must be adjacent and ordered en then es: ${pair.en}, ${pair.es}`,
      );
    }
  }

  if (Object.hasOwn(value, 'en') && Object.hasOwn(value, 'es')) {
    const enIndex = keys.indexOf('en');
    const esIndex = keys.indexOf('es');
    if (enIndex + 1 !== esIndex) {
      addFixtureError(
        collector,
        `${fixtureLocation(fileName, prefix)}: language keys must be adjacent and ordered en then es`,
      );
    }
  }

  for (const [key, item] of Object.entries(value)) {
    const isPublicText = /^(?:.+_)?(?:en|es)$/.test(key) && !key.startsWith('evidence_quote');
    if (isPublicText && typeof item === 'string' && UNWANTED_PUNCTUATION.test(item)) {
      addFixtureError(
        collector,
        `${fixtureLocation(fileName, childPath(prefix, key, false))}: use "quotes" and no semicolons`,
      );
    }
    validateFixtureNode(item, fileName, childPath(prefix, key, false), collector);
  }
}

function fixturePairEntries(entries) {
  const pairStarts = new Map();
  const pairedKeys = new Set();
  const keys = entries.map(([key]) => key);

  for (const pair of localizedPairs(Object.fromEntries(entries)).values()) {
    if (!pair.en || !pair.es) continue;
    const enIndex = keys.indexOf(pair.en);
    const esIndex = keys.indexOf(pair.es);
    pairStarts.set(Math.min(enIndex, esIndex), [pair.en, pair.es]);
    pairedKeys.add(pair.en);
    pairedKeys.add(pair.es);
  }

  if (keys.includes('en') && keys.includes('es')) {
    const enIndex = keys.indexOf('en');
    const esIndex = keys.indexOf('es');
    pairStarts.set(Math.min(enIndex, esIndex), ['en', 'es']);
    pairedKeys.add('en');
    pairedKeys.add('es');
  }

  const entriesByKey = new Map(entries);
  const reordered = [];
  for (let index = 0; index < entries.length; index += 1) {
    const [key, value] = entries[index];
    const pair = pairStarts.get(index);
    if (pair) {
      for (const pairKey of pair) {
        if (!entriesByKey.has(pairKey)) throw new Error(`cannot reorder missing fixture key ${pairKey}`);
        reordered.push([pairKey, entriesByKey.get(pairKey)]);
      }
    }
    if (!pairedKeys.has(key)) reordered.push([key, value]);
  }
  return reordered;
}

function reorderFixtureNode(value) {
  if (Array.isArray(value)) return value.map(item => reorderFixtureNode(item));
  if (!isPlainObject(value)) return value;

  const entries = Object.entries(value).map(([key, item]) => [key, reorderFixtureNode(item)]);
  return Object.fromEntries(fixturePairEntries(entries));
}

function validateFixtures(root, fixtures) {
  const errors = [];
  for (const { fileName, value } of fixtures) {
    const collector = { errors: [], omitted: 0 };
    validateFixtureNode(value, fileName, '', collector);
    errors.push(...collector.errors);
    if (collector.omitted > 0) {
      errors.push(
        `${FIXTURES_DIRECTORY}/${fileName}: ${collector.omitted} additional translation order errors omitted`,
      );
    }
  }
  return { errors };
}

async function fixFixtureOrder(root, fixtures) {
  for (const { fileName, raw, value } of fixtures) {
    const formatted = `${JSON.stringify(reorderFixtureNode(value), null, 2)}\n`;
    if (raw === formatted) continue;

    const filePath = fixturesPath(root, fileName);
    const temporaryPath = `${filePath}.${process.pid}.tmp`;
    await writeFile(temporaryPath, formatted, 'utf8');
    await rename(temporaryPath, filePath);
  }
}

async function fixCatalogOrder(root, catalogs) {
  const canonical = catalogs.get(CANONICAL_LANGUAGE);
  if (!canonical) return;

  for (const language of LANGUAGES) {
    if (language === CANONICAL_LANGUAGE || !catalogs.has(language)) continue;

    const filePath = messagesPath(root, language);
    const formatted = `${JSON.stringify(reorderCatalog(canonical, catalogs.get(language)), null, 2)}\n`;
    if ((await readFile(filePath, 'utf8')) === formatted) continue;

    const temporaryPath = `${filePath}.${process.pid}.tmp`;
    await writeFile(temporaryPath, formatted, 'utf8');
    await rename(temporaryPath, filePath);
  }
}

function parseArguments(arguments_) {
  const options = { fix: false, root: DEFAULT_ROOT };
  for (let index = 0; index < arguments_.length; index += 1) {
    const argument = arguments_[index];
    if (argument === '--fix') {
      options.fix = true;
    } else if (argument === '--root') {
      const root = arguments_[index + 1];
      if (!root) throw new Error('--root requires a path');
      options.root = path.resolve(root);
      index += 1;
    } else if (argument === '--help' || argument === '-h') {
      options.help = true;
    } else {
      throw new Error(`unknown argument: ${argument}`);
    }
  }
  return options;
}

function printFailure(errors) {
  console.error('i18n validation failed:');
  for (const error of errors) console.error(`- ${error}`);
}

export async function checkI18n({ root = DEFAULT_ROOT, fix = false } = {}) {
  let { catalogs, errors } = await loadCatalogs(root);
  if (errors.length > 0) return { errors };

  let fixtureResult = await loadFixtures(root);
  errors.push(...fixtureResult.errors);
  if (errors.length > 0) return { errors };

  if (fix) {
    await fixCatalogOrder(root, catalogs);
    await fixFixtureOrder(root, fixtureResult.fixtures);
    ({ catalogs, errors } = await loadCatalogs(root));
    if (errors.length > 0) return { errors };
    fixtureResult = await loadFixtures(root);
    errors.push(...fixtureResult.errors);
    if (errors.length > 0) return { errors };
  }

  const canonical = catalogs.get(CANONICAL_LANGUAGE);
  if (!canonical) return { errors: ['canonical English catalog is unavailable'] };

  const canonicalDescription = describeCatalog(canonical);
  for (const language of LANGUAGES) {
    const catalog = catalogs.get(language);
    if (!catalog) continue;
    errors.push(...validateCatalog(root, language, catalog, canonicalDescription).errors);
  }
  errors.push(...validateFixtures(root, fixtureResult.fixtures).errors);

  return {
    errors,
    keyCount: canonicalDescription.kinds.size,
    localeCount: LANGUAGES.length,
    fixtureCount: fixtureResult.fixtures.length,
  };
}

async function main() {
  const options = parseArguments(process.argv.slice(2));
  if (options.help) {
    console.log('Usage: node frontend/scripts/check-i18n.mjs [--fix] [--root PATH]');
    return 0;
  }

  const result = await checkI18n(options);
  if (result.errors.length > 0) {
    printFailure(result.errors);
    return 1;
  }

  console.log(
    `i18n validation passed (${result.keyCount} entries across ${result.localeCount} locales and ${result.fixtureCount} fixture files).`,
  );
  return 0;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    process.exitCode = await main();
  } catch (error) {
    printFailure([error instanceof Error ? error.message : String(error)]);
    process.exitCode = 1;
  }
}
