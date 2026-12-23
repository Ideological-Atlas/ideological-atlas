import { expect, it } from 'vitest';
import { possibleValues, ruleRequest } from './rules';

it('dirige cada regla a quien se hace visible', () => {
  const draft = { target: 'objetivo', trigger: 'pais', values: ['España'] };
  expect(ruleRequest({ kind: 'axis', ...draft })).toMatchObject({
    path: 'axes/objetivo/rules/',
    body: { conditioner_uuid: 'pais', condition_values: ['España'] },
  });
  expect(ruleRequest({ kind: 'conditioner', ...draft })).toMatchObject({
    path: 'conditioners/pais/rules/',
    body: { conditioner_uuid: 'objetivo' },
  });
});

it('ofrece las respuestas de cada condicionante', () => {
  expect(possibleValues({ type: 'axis_range' })).toEqual(['true', 'false']);
  expect(possibleValues({ type: 'categorical', accepted_values: ['A', 'B'] })).toEqual(['A', 'B', 'Indiferente']);
  expect(possibleValues({ type: 'categorical', accepted_values: ['Indifferent', 'B'] })).toEqual(['Indifferent', 'B']);
  expect(possibleValues({ type: 'boolean' }, 'Indifferent')).toEqual(['true', 'false', 'Indifferent']);
  expect(possibleValues({ type: 'text', accepted_values: [] })).toBeUndefined();
});
