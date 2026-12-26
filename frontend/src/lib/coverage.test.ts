import { expect, test } from 'vitest';
import { minimumCoverage } from './coverage';

test('only the last level accepts thirty percent coverage', () => {
  expect([1, 2, 3, 4].map(level => minimumCoverage(level))).toEqual([0.7, 0.7, 0.7, 0.3]);
  expect([1, 2, 3, 4].map(level => minimumCoverage(level, 'opinion'))).toEqual([0.7, 0.7, 0.7, 0.2]);
  expect(minimumCoverage()).toBe(0.7);
});
