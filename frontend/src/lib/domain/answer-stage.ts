import type { AtlasStore } from '@/types/atlas';
import { hasEnoughAnswers, isNumericAnswer, MINIMUM_ANSWERS } from './comparison-minimum';

export type AnswerStage = 'none' | 'started' | 'comparable';

type StoredAnswers = Pick<AtlasStore, 'complexities' | 'sections' | 'axes' | 'answers' | 'conditionerAnswers'>;
type LoadState = Pick<AtlasStore, 'isInitialized' | 'isAnswersInitialized'>;

const ENOUGH_HOWEVER_SPREAD = MINIMUM_ANSWERS * 4;

const countNumeric = ({ answers }: Pick<AtlasStore, 'answers'>) =>
  Object.values(answers).filter(isNumericAnswer).length;

export function answerStage(state: StoredAnswers): AnswerStage {
  const numeric = countNumeric(state);
  if (numeric >= ENOUGH_HOWEVER_SPREAD || (numeric >= MINIMUM_ANSWERS && hasEnoughAnswers(state))) return 'comparable';
  return Object.keys(state.answers).length || Object.keys(state.conditionerAnswers).length ? 'started' : 'none';
}

export function isAnswerStageUncertain(state: StoredAnswers & LoadState, isAuthenticated: boolean) {
  if (answerStage(state) === 'comparable') return false;
  return isAuthenticated ? !state.isAnswersInitialized : !state.isInitialized && countNumeric(state) >= MINIMUM_ANSWERS;
}

export function isAtlasComplete(progressMap: Record<string, number>) {
  const levels = Object.values(progressMap);
  return levels.length > 0 && levels.every(progress => progress === 100);
}
