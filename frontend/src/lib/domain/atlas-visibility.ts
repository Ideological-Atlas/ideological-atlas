import { chosenOptions, joinOptions } from '@/lib/domain/context-options';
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

const AXIS_START = -100;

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
 * A derived context is active when `axis_min_value < value <= axis_max_value`. A range that
 * starts at the end of the axis includes that end: -100 is the strongest answer, not a gap.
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
      const lower = conditioner.axis_min_value ?? AXIS_START;
      const min = lower <= AXIS_START ? -Infinity : lower;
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

/**
 * Rewrites the stored answers in the language of the loaded questionnaire. They are kept as the
 * visitor read them, so after a change of language no rule would recognise them and the answers
 * that depend on them would be removed.
 */
export const translateConditionerAnswers = (
  answers: AnswersByConditioner,
  conditioners: (IdeologyConditioner & { accepted_values_translated?: string[] | null })[],
): AnswersByConditioner => {
  const byUuid = new Map(conditioners.map(item => [normalizeUuid(item.uuid), item]));
  return Object.fromEntries(
    Object.entries(answers).map(([uuid, answer]) => {
      const item = byUuid.get(normalizeUuid(uuid));
      const values = item?.accepted_values ?? [];
      const translated = chosenOptions(answer).map(option => {
        if (values.includes(option)) return option;
        const position = item?.accepted_values_translated?.indexOf(option) ?? -1;
        return values[position] ?? option;
      });
      return [uuid, joinOptions(translated)];
    }),
  );
};

/** Every context question takes this answer, whether or not it lists it as an option. */
export const INDIFFERENT = 'Indiferente';

const INDIFFERENT_TERMS = [INDIFFERENT.toLowerCase(), 'indifferent'];

export const isIndifferentAnswer = (answer: unknown): boolean =>
  INDIFFERENT_TERMS.includes(
    String(answer ?? '')
      .trim()
      .toLowerCase(),
  );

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
      const options: unknown[] = accepted;
      return (
        chosenOptions(userAnswer).some(option => options.includes(option)) ||
        (isIndifferentAnswer(userAnswer) && accepted.some(isIndifferentAnswer))
      );
    }
    return accepted === userAnswer;
  });
};
