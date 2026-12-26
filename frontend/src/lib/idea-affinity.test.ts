import { expect, it } from 'vitest';
import { ideaAffinity } from './idea-affinity';

it('weighs every question and never goes below 0', () => {
  expect(
    ideaAffinity([
      { score: 100, weight: 50 },
      { score: 0, weight: 150 },
    ]),
  ).toBe(25);
  expect(ideaAffinity([{ score: -80, weight: 100 }])).toBe(0);
  expect(ideaAffinity([])).toBe(0);
});
