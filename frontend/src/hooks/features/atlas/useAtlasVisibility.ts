import { useCallback, useMemo } from 'react';
import { useAtlasStore } from '@/store/useAtlasStore';
import {
  checkVisibility as evaluateVisibility,
  computeVirtualConditionerAnswers,
  mergeConditionerAnswers,
  type ConditionRule,
} from '@/lib/domain/atlas-visibility';

export function useAtlasVisibility() {
  const { conditioners, answers, conditionerAnswers } = useAtlasStore();

  const virtualConditionerAnswers = useMemo(
    () => computeVirtualConditionerAnswers(answers, Object.values(conditioners).flat()),
    [conditioners, answers],
  );

  const combinedConditionerAnswers = useMemo(() => {
    return mergeConditionerAnswers(conditionerAnswers, virtualConditionerAnswers);
  }, [conditionerAnswers, virtualConditionerAnswers]);

  const checkVisibility = useCallback(
    (rulesInput: string | ConditionRule[] | undefined | null) =>
      evaluateVisibility(rulesInput, combinedConditionerAnswers),
    [combinedConditionerAnswers],
  );

  return {
    checkVisibility,
    combinedConditionerAnswers,
  };
}
