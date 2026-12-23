import { expect, it } from 'vitest';
import { sharedAnswers } from './shared-answers';

it('reads the axes and the context questions of a shared result', () => {
  const answer = { value: -40, margin_left: 5, margin_right: 0, is_indifferent: false };
  expect(
    sharedAnswers({
      axis: [{ uuid: 'axis', ...answer }],
      conditioners: [
        { uuid: 'country', value: 'España' },
        { uuid: 'languages', value: 'Inglés|Chino' },
      ],
    }),
  ).toEqual({ axes: { axis: answer }, conditioners: { country: 'España', languages: 'Inglés|Chino' } });
});

it('accepts a result without answers', () => {
  expect(sharedAnswers(undefined)).toEqual({ axes: {}, conditioners: {} });
});
