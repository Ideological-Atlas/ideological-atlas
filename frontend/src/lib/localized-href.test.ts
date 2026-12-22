import { expect, test } from 'vitest';
import { localizedHref } from './localized-href';

test('internal addresses get the language once', () => {
  expect(localizedHref('es', '/login')).toBe('/es/login');
  expect(localizedHref('es', '/')).toBe('/es');
  expect(localizedHref('es', '/entities/vox')).toBe('/es/entities/vox');
  for (const href of [
    '/en',
    '/en/login',
    '/es?a=1',
    '/api/x',
    '#content',
    '//cdn.test/a',
    'https://a.test/',
    'mailto:a@b.c',
  ])
    expect(localizedHref('es', href)).toBe(href);
});
