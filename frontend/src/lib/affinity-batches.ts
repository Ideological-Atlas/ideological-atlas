import { PerformanceService } from '@/lib/performance-client/services/PerformanceService';
import type { AffinityBatchRequest } from '@/lib/performance-client/models/AffinityBatchRequest';
import type { IdeologyAffinitySummary } from '@/lib/performance-client/models/IdeologyAffinitySummary';
import { cachedRead } from './read-cache';

export type AffinityScores = Record<string, IdeologyAffinitySummary | null>;
type Source = Omit<AffinityBatchRequest, 'ideology_uuids'>;

export async function loadAffinityBatches(
  ids: string[],
  source: Source,
  scope: string,
  signal: AbortSignal,
  onProgress: (scores: AffinityScores, completed: number) => void,
) {
  const batches: string[][] = [];
  for (let index = 0; index < ids.length; index += 25) batches.push(ids.slice(index, index + 25));
  let next = 0;
  let completed = 0;
  const scores: AffinityScores = {};
  async function worker() {
    while (!signal.aborted && next < batches.length) {
      const batch = batches[next++];
      try {
        const result = await cachedRead(`${scope}:affinity:${JSON.stringify([source, batch])}`, () =>
          PerformanceService.ideologyAffinities({ requestBody: { ...source, ideology_uuids: batch } }),
        );
        if (signal.aborted) return;
        batch.forEach(id => {
          scores[id] = null;
        });
        result.results.forEach(item => {
          scores[item.ideology_uuid] = item;
        });
      } catch {
        if (signal.aborted) return;
        batch.forEach(id => {
          scores[id] = null;
        });
      }
      completed += batch.length;
      onProgress({ ...scores }, completed);
    }
  }
  await Promise.all([worker(), worker()]);
  return scores;
}
