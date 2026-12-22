import type { AtlasStore } from '@/types/atlas';

/** Numeric answers a level needs before it can be compared; the API applies the same rule. */
export const MINIMUM_ANSWERS = 3;

export const isNumericAnswer = (answer: { value: number | null; is_indifferent?: boolean } | undefined) =>
  typeof answer?.value === 'number' && !answer.is_indifferent;

/** Whether any level has enough answers for the comparison to return something. */
export function hasEnoughAnswers({
  complexities,
  sections,
  axes,
  answers,
}: Pick<AtlasStore, 'complexities' | 'sections' | 'axes' | 'answers'>) {
  return complexities.some(({ uuid }) => {
    const level = (sections[uuid] ?? []).flatMap(section => axes[section.uuid] ?? []);
    const answered = level.filter(axis => isNumericAnswer(answers[axis.uuid])).length;
    return answered > 0 && answered >= Math.min(MINIMUM_ANSWERS, level.length);
  });
}
