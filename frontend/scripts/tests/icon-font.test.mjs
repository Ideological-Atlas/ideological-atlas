import assert from 'node:assert/strict';
import test from 'node:test';
import { iconsInMessages, iconsInSource, knownIcons, unknownIcons } from '../icon-font.mjs';

const known = new Set(['close', 'menu', 'map']);

test('finds icons written as text, as a literal and in the messages', () => {
  const source = `<span className="material-symbols-outlined">{open ? 'close' : "menu"}</span><span>map</span> other`;
  assert.deepEqual(iconsInSource(source, known), ['close', 'menu', 'map']);
  assert.deepEqual(iconsInMessages({ a: { icon_x: 'map', title: 'menu' } }, known), ['map']);
});

test('reports a renamed icon, but not the state it depends on', () => {
  const source = `<span className="material-symbols-outlined">{state === 'done' ? 'close' : 'expand_more'}</span>`;
  assert.deepEqual(unknownIcons(source, known), ['expand_more']);
});

test('reads the catalogue of the installed package', async () => {
  assert.ok((await knownIcons()).has('arrow_forward'));
});
