import type { AnswerData } from '@/types/atlas';

interface SharedAnswers {
  axis?: ({ uuid: string } & AnswerData)[];
  conditioners?: { uuid: string; value: string }[];
}

/** Answers of a shared result by question, as the atlas keeps the reader's own. */
export function sharedAnswers(answers: SharedAnswers | null | undefined): {
  axes: Record<string, AnswerData>;
  conditioners: Record<string, string>;
} {
  return {
    axes: Object.fromEntries((answers?.axis ?? []).map(({ uuid, ...answer }) => [uuid, answer])),
    conditioners: Object.fromEntries((answers?.conditioners ?? []).map(({ uuid, value }) => [uuid, value])),
  };
}
