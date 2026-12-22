import { expect, it } from 'vitest';
import { hasEnoughAnswers } from './comparison-minimum';

const structure = {
  complexities: [{ uuid: 'one' }, { uuid: 'many' }],
  sections: { one: [{ uuid: 's1' }], many: [{ uuid: 's2' }, { uuid: 's3' }] },
  axes: { s1: [{ uuid: 'a' }], s2: [{ uuid: 'b' }, { uuid: 'c' }], s3: [{ uuid: 'd' }, { uuid: 'e' }] },
} as unknown as Parameters<typeof hasEnoughAnswers>[0];
const check = (answers: Record<string, number | null>) =>
  hasEnoughAnswers({
    ...structure,
    answers: Object.fromEntries(
      Object.entries(answers).map(([uuid, value]) => [uuid, { value, is_indifferent: value === null }]),
    ),
  });

it('needs three numeric answers in one level, or all of a shorter one', () => {
  expect(check({})).toBe(false);
  expect(check({ b: 1, c: 2 })).toBe(false);
  expect(check({ b: 1, c: 2, d: null })).toBe(false);
  expect(check({ b: 1, c: 2, d: 0 })).toBe(true);
  expect(check({ a: 0 })).toBe(true);
});
