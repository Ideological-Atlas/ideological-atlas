import { TypeEnum } from '@/lib/client/models/TypeEnum';
import type { IdeologyAxisConditioner } from '@/lib/client/models/IdeologyAxisConditioner';
import type { IdeologyConditioner } from '@/lib/client/models/IdeologyConditioner';
import type { IdeologySectionConditioner } from '@/lib/client/models/IdeologySectionConditioner';
import type { AnswerData } from '@/types/atlas';

/**
 * Rules arrive from the API already hydrated with their conditioner, but the store
 * also accepts locally built rules, hence the loose shape.
 */
export interface LocalConditionerRule {
  uuid?: string;
  source_conditioner_uuid?: string;
  condition_values?: string | number | boolean | (string | number | boolean)[];
  conditioner?: IdeologyConditioner;
}

export type ConditionRule = IdeologySectionConditioner | IdeologyAxisConditioner | LocalConditionerRule;

export type AnswersByConditioner = Record<string, string>;

export const normalizeUuid = (uuid?: string | null): string => (uuid ? uuid.replace(/-/g, '') : '');

export const parseRules = (rules: string | unknown[] | undefined | null): ConditionRule[] => {
  if (Array.isArray(rules)) return rules as ConditionRule[];
  if (typeof rules === 'string') {
    try {
      return JSON.parse(rules) as ConditionRule[];
    } catch {
      return [];
    }
  }
  return [];
};

const normalizeAnswers = <T>(answers: Record<string, T>): Record<string, T> => {
  const normalized: Record<string, T> = {};
  Object.entries(answers).forEach(([key, value]) => {
    normalized[normalizeUuid(key)] = value;
  });
  return normalized;
};

/**
 * Resolves the value of every `axis_range` conditioner from the user's axis answers.
 *
 * A derived context is active when `axis_min_value < value <= axis_max_value`.
 * Marking the source axis as indifferent leaves the context inactive: the user has
 * not taken a side, so the follow-up questions that depend on it must not appear.
 */
export const computeVirtualConditionerAnswers = (
  axisAnswers: Record<string, AnswerData>,
  conditioners: IdeologyConditioner[],
): AnswersByConditioner => {
  const normalizedAxes = normalizeAnswers(axisAnswers);
  const computed: AnswersByConditioner = {};

  conditioners.forEach(conditioner => {
    if (conditioner.type !== TypeEnum.AXIS_RANGE || !conditioner.source_axis_uuid) return;

    const axisAnswer = normalizedAxes[normalizeUuid(conditioner.source_axis_uuid)];
    let result = 'false';

    if (axisAnswer && !axisAnswer.is_indifferent && axisAnswer.value !== null) {
      const min = conditioner.axis_min_value ?? -Infinity;
      const max = conditioner.axis_max_value ?? Infinity;
      if (axisAnswer.value > min && axisAnswer.value <= max) {
        result = 'true';
      }
    }

    computed[normalizeUuid(conditioner.uuid)] = result;
  });

  return computed;
};

/**
 * Merges the answers stored for `axis_range` sources with the stored conditioner answers.
 * Derived values win because the user never types them.
 */
export const mergeConditionerAnswers = (
  conditionerAnswers: AnswersByConditioner,
  virtualAnswers: AnswersByConditioner,
): AnswersByConditioner => ({
  ...normalizeAnswers(conditionerAnswers),
  ...virtualAnswers,
});

export const checkVisibility = (
  rulesInput: string | ConditionRule[] | undefined | null,
  conditionerAnswers: AnswersByConditioner,
): boolean => {
  const rules = parseRules(rulesInput);
  if (!rules || rules.length === 0) return true;

  return rules.every(rule => {
    let rawSourceUuid: string | undefined;

    if ('source_conditioner_uuid' in rule && rule.source_conditioner_uuid) {
      rawSourceUuid = rule.source_conditioner_uuid;
    } else if ('conditioner' in rule && rule.conditioner?.uuid) {
      rawSourceUuid = rule.conditioner.uuid;
    }

    if (!rawSourceUuid) return true;

    const userAnswer = conditionerAnswers[normalizeUuid(rawSourceUuid)];
    if (!userAnswer) return false;

    let accepted = rule.condition_values;
    const nestedConditioner = 'conditioner' in rule ? rule.conditioner : undefined;
    const isAxisRange = nestedConditioner?.type === TypeEnum.AXIS_RANGE;
    const hasNoValues = !accepted || (Array.isArray(accepted) && accepted.length === 0);

    if (hasNoValues && isAxisRange) {
      accepted = ['true'];
    }

    if (Array.isArray(accepted)) {
      return accepted.includes(userAnswer);
    }
    return accepted === userAnswer;
  });
};
