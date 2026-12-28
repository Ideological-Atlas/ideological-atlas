import { expect, it } from 'vitest';
import { answerStage, isAnswerStageUncertain, isAtlasComplete } from './answer-stage';

const structure = {
  complexities: [{ uuid: 'one' }, { uuid: 'two' }],
  sections: { one: [{ uuid: 's1' }], two: [{ uuid: 's2' }] },
  axes: { s1: ['a', 'b', 'c'].map(uuid => ({ uuid })), s2: ['d', 'e', 'f'].map(uuid => ({ uuid })) },
};
const unloaded = { complexities: [], sections: {}, axes: {} };
const state = (answers: Record<string, number | null>, loaded = true, conditionerAnswers = {}) =>
  ({
    ...(loaded ? structure : unloaded),
    isInitialized: loaded,
    isAnswersInitialized: loaded,
    answers: Object.fromEntries(
      Object.entries(answers).map(([uuid, value]) => [uuid, { value, is_indifferent: value === null }]),
    ),
    conditionerAnswers,
  }) as unknown as Parameters<typeof isAnswerStageUncertain>[0];
const many = Object.fromEntries(Array.from({ length: 12 }, (_, index) => [`x${index}`, 0]));

it('needs three numeric answers in the same level to compare', () => {
  expect(answerStage(state({}))).toBe('none');
  expect(answerStage(state({ a: null }))).toBe('started');
  expect(answerStage(state({ a: 0, b: 40, c: null }))).toBe('started');
  expect(answerStage(state({ a: 0, b: 40, d: 10 }))).toBe('started');
  expect(answerStage(state({ a: 0, b: 40, c: -80 }))).toBe('comparable');
});

it('counts the context questions as progress', () => {
  expect(answerStage(state({}, true, { country: 'es' }))).toBe('started');
});

it('only asks for the questionnaire while it can change the result', () => {
  expect(isAnswerStageUncertain(state({}, false), false)).toBe(false);
  expect(isAnswerStageUncertain(state({ a: 0, b: 40, d: 10 }, false), false)).toBe(true);
  expect(isAnswerStageUncertain(state({ a: 0, b: 40, d: 10 }), false)).toBe(false);
  expect(answerStage(state(many, false))).toBe('comparable');
  expect(isAnswerStageUncertain(state(many, false), true)).toBe(false);
});

it('asks for the answers of the account while this device lacks them', () => {
  expect(isAnswerStageUncertain(state({}, false), true)).toBe(true);
  expect(isAnswerStageUncertain(state({}), true)).toBe(false);
});

it('is complete only when every level is', () => {
  expect(isAtlasComplete({})).toBe(false);
  expect(isAtlasComplete({ one: 100, two: 99 })).toBe(false);
  expect(isAtlasComplete({ one: 100, two: 100 })).toBe(true);
});
