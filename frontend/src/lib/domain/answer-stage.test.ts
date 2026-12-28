import { expect, it } from 'vitest';
import { answerStage, isAtlasComplete } from './answer-stage';

const answer = (value: number | null) => ({ value, is_indifferent: value === null });

it('only counts numeric answers towards a comparison', () => {
  expect(answerStage({})).toBe('none');
  expect(answerStage({ a: answer(null) })).toBe('started');
  expect(answerStage({ a: answer(0), b: answer(40), c: answer(null) })).toBe('started');
  expect(answerStage({ a: answer(0), b: answer(40), c: answer(-80) })).toBe('comparable');
});

it('is complete only when every level is', () => {
  expect(isAtlasComplete({})).toBe(false);
  expect(isAtlasComplete({ one: 100, two: 99 })).toBe(false);
  expect(isAtlasComplete({ one: 100, two: 100 })).toBe(true);
});
