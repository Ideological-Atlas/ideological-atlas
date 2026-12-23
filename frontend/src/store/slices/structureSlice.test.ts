import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { CancelablePromise } from '@/lib/client/core/CancelablePromise';
import { createStore } from 'zustand/vanilla';
import { createStructureSlice } from './structureSlice';
import { createSyncSlice } from './syncSlice';
import type { AtlasStore } from '@/types/atlas';
import { PerformanceService } from '@/lib/performance-client/services/PerformanceService';
import { clearReadCache } from '@/lib/read-cache';

const session = vi.hoisted(() => ({
  isAuthenticated: false,
  accessToken: null as string | null,
  user: { uuid: 'user-a', is_verified: true, is_superuser: true },
}));
vi.mock('@/store/useAuthStore', () => ({ useAuthStore: { getState: () => session } }));
vi.mock('@/lib/api-config', () => ({ getApiLocale: () => 'es' }));
vi.mock('@/lib/catalog', () => ({
  requestScope: () => (session.isAuthenticated ? 'es:user-a:admin' : 'es:anonymous'),
}));
vi.mock('@/lib/client/auth/clean-actions', () => ({
  refreshAuthTokenClean: async () => {
    session.accessToken = 'restored';
    return { success: true };
  },
}));
vi.mock('@/lib/performance-client/services/PerformanceService', () => ({
  PerformanceService: {
    structureBootstrap: vi.fn(),
    personalAnswers: vi.fn(),
  },
}));
const bootstrap = { version: 'v1', complexities: [], sections: {}, axes: {}, conditioners: {} };
const store = () =>
  createStore<AtlasStore>()(
    (set, get, api) =>
      ({
        ...createStructureSlice(set, get, api),
        ...createSyncSlice(set, get, api),
        answers: {},
        conditionerAnswers: {},
      }) as AtlasStore,
  );

beforeEach(() => {
  session.isAuthenticated = false;
  session.accessToken = null;
  vi.mocked(PerformanceService.structureBootstrap).mockResolvedValue(bootstrap);
  vi.mocked(PerformanceService.personalAnswers).mockResolvedValue({ axis: [], conditioners: [] });
});
afterEach(() => {
  clearReadCache();
  vi.resetAllMocks();
  vi.useRealTimers();
});

it('uses the hydrated session and deduplicates controller effects', async () => {
  session.isAuthenticated = true;
  const state = store();
  vi.mocked(PerformanceService.structureBootstrap).mockImplementation(() => {
    expect(session.accessToken).toBe('restored');
    return new CancelablePromise(resolve => resolve(bootstrap));
  });
  await Promise.all([state.getState().fetchAllData(), state.getState().fetchAllData()]);
  expect(PerformanceService.structureBootstrap).toHaveBeenCalledTimes(1);
  expect(PerformanceService.personalAnswers).toHaveBeenCalledTimes(1);
  expect(state.getState().isAnswersInitialized).toBe(true);
});

it('keeps failed loads retryable', async () => {
  const state = store();
  vi.mocked(PerformanceService.structureBootstrap).mockRejectedValueOnce(new Error('offline'));
  await state.getState().fetchAllData();
  expect(state.getState().isInitialized).toBe(false);
  expect(state.getState().structureError).toBe('offline');
  await state.getState().fetchAllData();
  expect(state.getState().isInitialized).toBe(true);
  expect(state.getState().structureError).toBeNull();
});

it('does not commit a pending response after resetting the session', async () => {
  const state = store();
  const pending = state.getState().fetchAllData();
  state.getState().resetStructure();
  await pending;
  expect(state.getState().isInitialized).toBe(false);
});

it('does not extend freshness when reusing a cached bootstrap', async () => {
  vi.useFakeTimers();
  const state = store();
  await state.getState().fetchAllData();
  vi.advanceTimersByTime(29_000);
  state.getState().resetStructure();
  await state.getState().fetchAllData();
  expect(PerformanceService.structureBootstrap).toHaveBeenCalledTimes(1);
  vi.advanceTimersByTime(2_000);
  await state.getState().fetchAllData();
  expect(PerformanceService.structureBootstrap).toHaveBeenCalledTimes(2);
});

it('rewrites the stored context answers in the language that loads', async () => {
  const state = store();
  state.setState({ conditionerAnswers: { country: 'Spain' } });
  vi.mocked(PerformanceService.structureBootstrap).mockResolvedValue({
    ...bootstrap,
    conditioners: {
      level: [
        {
          uuid: 'country',
          name: 'País',
          type: 'categorical',
          accepted_values: ['España'],
          accepted_values_translated: ['Spain'],
        },
      ],
    },
  });
  await state.getState().fetchAllData();
  expect(state.getState().conditionerAnswers).toEqual({ country: 'España' });
});
