import { afterEach, expect, it, vi } from 'vitest';
import { loadAffinityBatches } from './affinity-batches';
import { clearReadCache } from './read-cache';
import { PerformanceService } from '@/lib/performance-client/services/PerformanceService';

vi.mock('@/lib/performance-client/services/PerformanceService', () => ({
  PerformanceService: { ideologyAffinities: vi.fn() },
}));
afterEach(() => {
  clearReadCache();
  vi.resetAllMocks();
});

it('loads 76 scores in four calls with at most two in flight', async () => {
  let active = 0;
  let peak = 0;
  vi.mocked(PerformanceService.ideologyAffinities).mockImplementation(({ requestBody }) => {
    active++;
    peak = Math.max(peak, active);
    return new Promise(resolve =>
      setTimeout(() => {
        active--;
        resolve({
          version: 'v1',
          errors: {},
          results: requestBody.ideology_uuids.map(ideology_uuid => ({
            ideology_uuid,
            relevant_affinity: 42,
            total_affinity: 42,
            complexities: [],
          })),
        });
      }, 0),
    ) as ReturnType<typeof PerformanceService.ideologyAffinities>;
  });
  const ids = Array.from({ length: 76 }, (_, i) => String(i));
  const progress = vi.fn();
  const result = await loadAffinityBatches(ids, { answers: {} }, 'es:anon:v1', new AbortController().signal, progress);
  expect(PerformanceService.ideologyAffinities).toHaveBeenCalledTimes(4);
  expect(peak).toBe(2);
  expect(Object.keys(result)).toHaveLength(76);
  expect(progress).toHaveBeenLastCalledWith(result, 76);
  await loadAffinityBatches(ids, { answers: {} }, 'es:anon:v1', new AbortController().signal, progress);
  expect(PerformanceService.ideologyAffinities).toHaveBeenCalledTimes(4);
});

it('marks a failed batch unavailable and continues the remaining batches', async () => {
  vi.mocked(PerformanceService.ideologyAffinities)
    .mockRejectedValueOnce(new Error('offline'))
    .mockResolvedValue({ version: 'v1', results: [], errors: {} });
  const result = await loadAffinityBatches(
    Array.from({ length: 26 }, (_, i) => String(i)),
    {},
    'user',
    new AbortController().signal,
    vi.fn(),
  );
  expect(Object.keys(result)).toHaveLength(26);
  expect(result['0']).toBeNull();
});

it('does not start requests after navigation cancels the consumer', async () => {
  const controller = new AbortController();
  controller.abort();
  await loadAffinityBatches(['a'], {}, 'user', controller.signal, vi.fn());
  expect(PerformanceService.ideologyAffinities).not.toHaveBeenCalled();
});
