import { useState, useEffect, useMemo, useCallback, useRef } from 'react';
import { useCatalog } from '@/hooks/useCatalog';
import { useAffinityScores } from '@/hooks/useAffinityScores';
import type { IdeologyAffinitySummary } from '@/lib/performance-client/models/IdeologyAffinitySummary';
import { useConfetti } from '@/hooks/useConfetti';

export function useDiscoveryController() {
  const { ideologies, isLoading, error, retry } = useCatalog();
  const { scores, progress, isCalculating, enabled } = useAffinityScores(ideologies.map(i => i.uuid));
  const { triggerConfetti } = useConfetti();
  const [dismissed, setDismissed] = useState(false);
  const announced = useRef(false);
  const getRelevantScore = useCallback(
    (score?: IdeologyAffinitySummary | null): number | null => score?.relevant_affinity ?? null,
    [],
  );
  const sortedIdeologies = useMemo(
    () =>
      [...ideologies].sort(
        (a, b) => (getRelevantScore(scores[b.uuid]) ?? -1) - (getRelevantScore(scores[a.uuid]) ?? -1),
      ),
    [ideologies, scores, getRelevantScore],
  );
  const loadingMap = Object.fromEntries(ideologies.map(i => [i.uuid, enabled && scores[i.uuid] === undefined]));

  const complete =
    !isLoading &&
    !isCalculating &&
    enabled &&
    progress === 100 &&
    ideologies.length > 0 &&
    ideologies.every(item => scores[item.uuid]);
  const top = sortedIdeologies[0];
  const winner = complete && top && (getRelevantScore(scores[top.uuid]) ?? 0) > 0 ? top : null;
  const isModalOpen = Boolean(winner) && !dismissed;
  useEffect(() => {
    if (winner && !announced.current) {
      announced.current = true;
      triggerConfetti(winner.color ? [winner.color] : undefined);
    }
  }, [winner, triggerConfetti]);

  return {
    state: {
      ideologies: sortedIdeologies,
      affinities: scores,
      loadingMap,
      isGlobalLoading: isLoading,
      winner,
      isModalOpen,
      getRelevantScore,
      progress,
      isCalculating,
      error,
    },
    actions: { closeModal: () => setDismissed(true), retry },
  };
}
