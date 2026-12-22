import type { AdminRow } from './form';

export type RuleKind = 'axis' | 'section' | 'conditioner';
export const RULE_KINDS: { value: RuleKind; resource: 'axes' | 'sections' | 'conditioners' }[] = [
  { value: 'axis', resource: 'axes' },
  { value: 'section', resource: 'sections' },
  { value: 'conditioner', resource: 'conditioners' },
];

export type RuleDraft = { kind: RuleKind; target: string; trigger: string; values: string[] };

/** Answers a conditioner can have, or undefined when it takes free text. */
export function possibleValues(conditioner?: AdminRow): string[] | undefined {
  if (!conditioner) return undefined;
  if (conditioner.type === 'boolean' || conditioner.type === 'axis_range') return ['true', 'false'];
  const accepted = conditioner.accepted_values as string[] | undefined;
  return accepted?.length ? accepted : undefined;
}

/**
 * Request that stores a rule. Between conditioners the API takes them the other way round: the
 * address names the one that decides and the body the one that appears.
 */
export function ruleRequest({ kind, target, trigger, values }: RuleDraft) {
  const resource = RULE_KINDS.find(item => item.value === kind)!.resource;
  const [owner, conditioner] = kind === 'conditioner' ? [trigger, target] : [target, trigger];
  return {
    path: `${resource}/${owner}/rules/`,
    body: { name: `Rule ${kind} ${target.slice(0, 8)}`, conditioner_uuid: conditioner, condition_values: values },
  };
}
