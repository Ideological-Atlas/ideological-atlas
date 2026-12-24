import { expect, test } from 'vitest';
import { minimumCoverage } from './coverage';

test('only the last level accepts thirty percent coverage', () => {
  expect([1, 2, 3, 4].map(minimumCoverage)).toEqual([0.7, 0.7, 0.7, 0.3]);
  expect(minimumCoverage()).toBe(0.7);
});
