import type { AnswerData } from '@/types/atlas';
import { isNumericAnswer, MINIMUM_ANSWERS } from './comparison-minimum';

export type AnswerStage = 'none' | 'started' | 'comparable';

export function answerStage(answers: Record<string, AnswerData>): AnswerStage {
  const given = Object.values(answers);
  if (given.filter(isNumericAnswer).length >= MINIMUM_ANSWERS) return 'comparable';
  return given.length > 0 ? 'started' : 'none';
}

export function isAtlasComplete(progressMap: Record<string, number>) {
  const levels = Object.values(progressMap);
  return levels.length > 0 && levels.every(progress => progress === 100);
}
