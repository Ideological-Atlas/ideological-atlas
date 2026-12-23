import { describe, expect, it } from 'vitest';

import { TypeEnum } from '@/lib/client/models/TypeEnum';
import type { IdeologyConditioner } from '@/lib/client/models/IdeologyConditioner';
import type { AnswerData } from '@/types/atlas';
import {
  checkVisibility,
  INDIFFERENT,
  isIndifferentAnswer,
  computeVirtualConditionerAnswers,
  mergeConditionerAnswers,
  translateConditionerAnswers,
} from '@/lib/domain/atlas-visibility';

const axisRangeConditioner = (
  uuid: string,
  sourceAxisUuid: string,
  axisMinValue: number | null,
  axisMaxValue: number | null,
): IdeologyConditioner => ({
  uuid,
  name: uuid,
  type: TypeEnum.AXIS_RANGE,
  condition_rules: [],
  source_axis_uuid: sourceAxisUuid,
  axis_min_value: axisMinValue,
  axis_max_value: axisMaxValue,
});

const rule = (conditioner: IdeologyConditioner, values?: (string | number | boolean)[]) => ({
  uuid: `rule-${conditioner.uuid}`,
  name: `rule-${conditioner.uuid}`,
  condition_values: values,
  conditioner,
});

const answer = (value: number | null, isIndifferent = false): AnswerData => ({
  value,
  margin_left: 0,
  margin_right: 0,
  is_indifferent: isIndifferent,
});

describe('computeVirtualConditionerAnswers', () => {
  const proMarket = axisRangeConditioner('cond-pro-market', 'axis-economy', 50, 100);

  it('activates the context when the answer is inside the range', () => {
    const computed = computeVirtualConditionerAnswers({ 'axis-economy': answer(100) }, [proMarket]);

    expect(computed['condpromarket']).toBe('true');
  });

  it('keeps the context inactive on the centre and on the opposite pole', () => {
    const computed = computeVirtualConditionerAnswers({ 'axis-economy': answer(0) }, [proMarket]);

    expect(computed['condpromarket']).toBe('false');
  });

  it('includes the end of the axis when the range starts there', () => {
    const planning = axisRangeConditioner('cond-planning', 'axis-economy', -100, -50);

    expect(computeVirtualConditionerAnswers({ 'axis-economy': answer(-100) }, [planning])['condplanning']).toBe('true');
    expect(computeVirtualConditionerAnswers({ 'axis-economy': answer(-49) }, [planning])['condplanning']).toBe('false');
  });

  it('excludes the lower bound and includes the upper bound', () => {
    const atLowerBound = computeVirtualConditionerAnswers({ 'axis-economy': answer(50) }, [proMarket]);
    const aboveLowerBound = computeVirtualConditionerAnswers({ 'axis-economy': answer(51) }, [proMarket]);

    expect(atLowerBound['condpromarket']).toBe('false');
    expect(aboveLowerBound['condpromarket']).toBe('true');
  });

  it('does not activate any context when the source axis is indifferent', () => {
    const computed = computeVirtualConditionerAnswers({ 'axis-economy': answer(null, true) }, [proMarket]);

    expect(computed['condpromarket']).toBe('false');
  });

  it('stays inactive while the source axis has no answer', () => {
    expect(computeVirtualConditionerAnswers({}, [proMarket])['condpromarket']).toBe('false');
  });
});

describe('checkVisibility', () => {
  const booleanConditioner = (uuid: string): IdeologyConditioner => ({
    uuid,
    name: uuid,
    type: TypeEnum.BOOLEAN,
    accepted_values: ['true', 'false'],
    condition_rules: [],
    source_axis_uuid: null,
    axis_min_value: null,
    axis_max_value: null,
  });

  it('shows everything without rules', () => {
    expect(checkVisibility([], {})).toBe(true);
    expect(checkVisibility(undefined, {})).toBe(true);
  });

  it('hides the item while the conditioner has no answer', () => {
    const conditioner = booleanConditioner('cond-gate');
    expect(checkVisibility([rule(conditioner, ['true'])], {})).toBe(false);
  });

  it('accepts any of the listed values', () => {
    const conditioner = booleanConditioner('cond-gate');
    const rules = [rule(conditioner, ['true'])];

    expect(checkVisibility(rules, { condgate: 'true' })).toBe(true);
    expect(checkVisibility(rules, { condgate: 'false' })).toBe(false);
  });

  it('requires every rule to match', () => {
    const first = booleanConditioner('cond-a');
    const second = booleanConditioner('cond-b');
    const rules = [rule(first, ['true']), rule(second, ['true'])];

    expect(checkVisibility(rules, { conda: 'true', condb: 'false' })).toBe(false);
    expect(checkVisibility(rules, { conda: 'true', condb: 'true' })).toBe(true);
  });

  it('matches the explicit truth value for an axis_range dependency', () => {
    const conditioner = axisRangeConditioner('cond-range', 'axis-economy', 50, 100);
    const rules = [rule(conditioner, ['true'])];

    expect(checkVisibility(rules, { condrange: 'true' })).toBe(true);
    expect(checkVisibility(rules, { condrange: 'false' })).toBe(false);
  });

  it('does not leak follow-up questions when the source axis is indifferent', () => {
    const proMonarchy = axisRangeConditioner('cond-monarchy', 'axis-regime', -100, -50);
    const proRepublic = axisRangeConditioner('cond-republic', 'axis-regime', 50, 100);
    const computed = computeVirtualConditionerAnswers({ 'axis-regime': answer(null, true) }, [
      proMonarchy,
      proRepublic,
    ]);
    const answers = mergeConditionerAnswers({}, computed);

    expect(checkVisibility([rule(proMonarchy)], answers)).toBe(false);
    expect(checkVisibility([rule(proRepublic)], answers)).toBe(false);
  });
});

describe('translateConditionerAnswers', () => {
  const country = {
    uuid: 'cond-country',
    name: 'Country',
    type: TypeEnum.CATEGORICAL,
    condition_rules: [],
    source_axis_uuid: null,
    accepted_values: ['France', 'Spain'],
    accepted_values_translated: ['Francia', 'España'],
  };

  it('keeps matching the rules after a change of language', () => {
    const translated = translateConditionerAnswers({ condcountry: 'España' }, [country]);

    expect(translated).toEqual({ condcountry: 'Spain' });
    expect(checkVisibility([rule(country, ['Spain'])], translated)).toBe(true);
  });

  it('handles every option of a question that takes several', () => {
    const translated = translateConditionerAnswers({ condcountry: 'España|Francia' }, [country]);

    expect(translated).toEqual({ condcountry: 'Spain|France' });
    expect(checkVisibility([rule(country, ['France'])], translated)).toBe(true);
    expect(checkVisibility([rule(country, ['Portugal'])], translated)).toBe(false);
  });

  it('leaves alone what it does not recognise', () => {
    const answers = { condcountry: 'Spain', other: 'España' };

    expect(translateConditionerAnswers(answers, [country])).toEqual(answers);
    expect(translateConditionerAnswers({ condcountry: 'Portugal' }, [country])).toEqual({ condcountry: 'Portugal' });
  });
});

describe('indifferent context answers', () => {
  const leave = {
    uuid: 'cond-leave',
    name: 'Leave',
    type: TypeEnum.BOOLEAN,
    condition_rules: [],
    source_axis_uuid: null,
    accepted_values: ['true', 'false'],
  };

  it('follows the rules that accept it, in either language', () => {
    for (const value of [INDIFFERENT, 'Indifferent']) {
      const answers = { condleave: value };

      expect(isIndifferentAnswer(value)).toBe(true);
      expect(checkVisibility([rule(leave, ['true'])], answers)).toBe(false);
      expect(checkVisibility([rule(leave, ['false', 'Indifferent'])], answers)).toBe(true);
    }
    expect(isIndifferentAnswer(undefined)).toBe(false);
  });
});
