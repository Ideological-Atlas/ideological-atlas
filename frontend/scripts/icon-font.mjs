#!/usr/bin/env node

/**
 * Keeps a small icon font with only the Material Symbols the site uses.
 *
 *   node scripts/icon-font.mjs            checks that the committed font has every icon in use
 *   node scripts/icon-font.mjs --update   downloads the subset again (needs network)
 *
 * An icon is "in use" when a string or a JSX text of `src`, or an `icon*` message, is exactly the
 * name of a Material Symbol. Some ordinary words match too ("link", "info"); each one costs a few
 * hundred bytes, which is cheaper than an icon that silently renders as text.
 */
import { readdir, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';

const ROOT = fileURLToPath(new URL('..', import.meta.url));
const FONT = path.join(ROOT, 'src/assets/fonts/material-symbols-subset.woff2');
const MANIFEST = path.join(ROOT, 'src/assets/fonts/material-symbols-subset.json');
const USER_AGENT = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36';

export async function knownIcons() {
  const types = await readFile(path.join(ROOT, 'node_modules/material-symbols/index.d.ts'), 'utf8');
  return new Set([...types.matchAll(/"([a-z0-9_]+)"/g)].map(match => match[1]));
}

export function iconsInSource(source, known) {
  const candidates = [
    ...source.matchAll(/(['"`])([a-z0-9_]+)\1/g),
    ...source.matchAll(/(>)\s*([a-z0-9_]+)\s*(?=<)/g),
  ].map(match => match[2]);
  return candidates.filter(name => known.has(name));
}

/**
 * Names inside an icon element that are not in the catalogue. Material Symbols renamed several
 * icons ("expand_more", "done") and the subset cannot include them by their old name.
 */
export function unknownIcons(source, known) {
  const elements = [...source.matchAll(/material-symbols-outlined[^>]*>([\s\S]*?)<\//g)].map(match => match[1]);
  return elements
    .flatMap(content => [
      ...content.matchAll(/(?<![=!]== )(['"])([a-z0-9_]+)\1/g),
      ...content.matchAll(/^(\s*)([a-z0-9_]+)\s*$/g),
    ])
    .map(match => match[2])
    .filter(name => !known.has(name));
}

export function iconsInMessages(messages, known) {
  return Object.entries(messages).flatMap(([key, value]) => {
    if (value && typeof value === 'object') return iconsInMessages(value, known);
    return /icon/i.test(key) && known.has(value) ? [value] : [];
  });
}

async function sourceFiles(directory) {
  const entries = await readdir(directory, { withFileTypes: true });
  const files = await Promise.all(
    entries.map(entry => {
      const target = path.join(directory, entry.name);
      if (entry.isDirectory()) return /client$/.test(entry.name) ? [] : sourceFiles(target);
      return /\.tsx?$/.test(entry.name) && !/\.test\.tsx?$/.test(entry.name) ? [target] : [];
    }),
  );
  return files.flat();
}

export async function usedIcons() {
  const known = await knownIcons();
  const icons = new Set();
  const unknown = [];
  for (const file of await sourceFiles(path.join(ROOT, 'src'))) {
    const source = await readFile(file, 'utf8');
    for (const icon of iconsInSource(source, known)) icons.add(icon);
    for (const icon of unknownIcons(source, known)) unknown.push(`${icon} (${path.relative(ROOT, file)})`);
  }
  if (unknown.length) throw new Error(`Not Material Symbols, or renamed: ${unknown.join(', ')}`);
  for (const language of ['es', 'en']) {
    const messages = JSON.parse(await readFile(path.join(ROOT, `messages/${language}.json`), 'utf8'));
    for (const icon of iconsInMessages(messages, known)) icons.add(icon);
  }
  return [...icons].sort();
}

async function update(icons) {
  const url = `https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined&icon_names=${icons.join(',')}`;
  const css = await fetch(url, { headers: { 'User-Agent': USER_AGENT } });
  if (!css.ok) throw new Error(`Google Fonts answered ${css.status}; is every icon name valid?`);
  const source = (await css.text()).match(/url\((https:\/\/fonts\.gstatic\.com\/[^)]+)\)/)?.[1];
  if (!source) throw new Error('Google Fonts returned no font file');
  const font = Buffer.from(await (await fetch(source)).arrayBuffer());
  if (font.subarray(0, 4).toString('latin1') !== 'wOF2') throw new Error('The downloaded file is not WOFF2');
  await writeFile(FONT, font);
  await writeFile(MANIFEST, `${JSON.stringify({ icons }, null, 2)}\n`);
  console.log(`Icon font updated: ${icons.length} icons, ${font.length} bytes`);
}

async function main() {
  const icons = await usedIcons();
  if (process.argv.includes('--update')) return update(icons);
  const included = new Set(JSON.parse(await readFile(MANIFEST, 'utf8')).icons);
  const missing = icons.filter(icon => !included.has(icon));
  if (missing.length) {
    console.error(`Icons missing from the font: ${missing.join(', ')}\nRun: pnpm icons:update`);
    process.exit(1);
  }
  console.log(`Icon font up to date (${icons.length} icons in use)`);
}

if (process.argv[1] === fileURLToPath(import.meta.url)) await main();
