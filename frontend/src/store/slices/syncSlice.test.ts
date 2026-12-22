import { beforeEach, expect, it, vi } from 'vitest';
import { CancelablePromise } from '@/lib/client/core/CancelablePromise';
import { ApiError } from '@/lib/client/core/ApiError';
import { AnswersSyncService } from '@/lib/client/services/AnswersSyncService';
import { PerformanceService } from '@/lib/performance-client/services/PerformanceService';
import { startSession } from '@/lib/client/auth/sync-actions';
import { refreshAuthTokenAction } from '@/actions/auth';
import { clearReadCache } from '@/lib/read-cache';
import type { Me } from '@/lib/client/models/Me';
import { useAtlasStore } from '@/store/useAtlasStore';
import { useAuthStore } from '@/store/useAuthStore';

vi.mock('@/lib/api-config', () => ({ getApiLocale: () => 'es' }));
vi.mock('@/actions/auth', () => ({ refreshAuthTokenAction: vi.fn(), logoutAction: vi.fn() }));
vi.mock('@/lib/client/services/AnswersSyncService', () => ({
  AnswersSyncService: { putBulk: vi.fn(), deleteAxis: vi.fn(), deleteConditioner: vi.fn() },
}));
vi.mock('@/lib/performance-client/services/PerformanceService', () => ({
  PerformanceService: { structureBootstrap: vi.fn(), personalAnswers: vi.fn() },
}));

// The mocked services only need the fields each test reads.
const later = <T>(value?: unknown) => new CancelablePromise<T>(resolve => resolve(value as T));
const failure = (status: number) =>
  new ApiError(
    { method: 'PUT', url: '/' },
    { url: '/', ok: false, status, statusText: '', body: null },
    `Error ${status}`,
  );
const user = (uuid: string) => ({ uuid, username: uuid, is_verified: false }) as unknown as Me;
const state = () => useAtlasStore.getState();
const saved = { saved_axes: 0, saved_conditioners: 0, skipped: 0 };

/** Minimal account: what the bulk endpoint confirms is what the next read returns. */
let remote: Record<string, number>;
const acceptBulk = () =>
  vi.mocked(AnswersSyncService.putBulk).mockImplementation(({ mode, axis }) => {
    for (const { uuid, answer } of axis) if (mode === 'overwrite' || !(uuid in remote)) remote[uuid] = answer.value!;
    return later(saved);
  });

beforeEach(async () => {
  vi.resetAllMocks();
  clearReadCache();
  remote = {};
  useAuthStore.setState({ user: null, accessToken: null, isAuthenticated: false });
  state().resetStructure();
  useAtlasStore.setState({
    answers: {},
    conditionerAnswers: {},
    pending: { axis: {}, conditioners: {} },
    answersOwner: null,
    syncState: 'idle',
  });
  vi.spyOn(console, 'error').mockImplementation(() => undefined);
  vi.mocked(PerformanceService.structureBootstrap).mockImplementation(() =>
    later({ version: 'v1', complexities: [], sections: {}, axes: {}, conditioners: {} }),
  );
  vi.mocked(PerformanceService.personalAnswers).mockImplementation(() =>
    later({
      axis: Object.entries(remote).map(([axis_uuid, value]) => ({
        axis_uuid,
        value,
        margin_left: 25,
        margin_right: 25,
        is_indifferent: false,
      })),
      conditioners: [],
    }),
  );
  vi.mocked(AnswersSyncService.deleteAxis).mockImplementation(() => later());
  await state().saveAnswer('a', { value: 40 });
  await state().saveAnswer('b', { value: -10 });
});

it('sends nothing while the visitor is a guest', () => {
  expect(AnswersSyncService.putBulk).not.toHaveBeenCalled();
  expect(state().pending).toEqual({ axis: {}, conditioners: {} });
});

it('keeps guest answers after signing up when the account cannot be written, and saves them on retry', async () => {
  vi.mocked(AnswersSyncService.putBulk).mockRejectedValue(failure(403));
  await startSession(user('new'), 'token');

  expect(Object.keys(state().answers)).toEqual(['a', 'b']);
  expect(state().syncState).toBe('error');
  expect(Object.keys(state().pending.axis)).toEqual(['a', 'b']);

  acceptBulk();
  await expect(state().retryPending()).resolves.toBe(true);
  expect(remote).toEqual({ a: 40, b: -10 });
  expect(state().pending.axis).toEqual({});
  expect(state().answers.a.value).toBe(40);
});

it('fills the gaps of an existing account without replacing its answers', async () => {
  remote = { b: 77, c: 5 };
  acceptBulk();
  await startSession(user('old'), 'token');
  expect(vi.mocked(AnswersSyncService.putBulk).mock.calls.map(([body]) => body.mode)).toEqual(['fill']);
  expect(Object.fromEntries(Object.entries(state().answers).map(([key, value]) => [key, value.value]))).toEqual({
    a: 40,
    b: 77,
    c: 5,
  });
});

it('saves without a verified email address', async () => {
  acceptBulk();
  await startSession(user('new'), 'token');
  await expect(state().saveAnswer('c', { value: 90 })).resolves.toBe(true);
  expect(remote.c).toBe(90);
});

it('keeps an edit whose request failed over the stale account value', async () => {
  acceptBulk();
  await startSession(user('new'), 'token');
  vi.mocked(AnswersSyncService.putBulk).mockRejectedValue(new TypeError('offline'));
  await expect(state().saveAnswer('a', { value: -80 })).resolves.toBe(false);
  state().resetStructure();
  await state().fetchAllData();
  expect(remote.a).toBe(40);
  expect(state().answers.a.value).toBe(-80);
});

it('isolates an answer the server refuses', async () => {
  vi.mocked(AnswersSyncService.putBulk).mockImplementation(({ axis }) => {
    if (axis.some(({ uuid }) => uuid === 'b')) return new CancelablePromise((_, reject) => reject(failure(422)));
    axis.forEach(({ uuid, answer }) => (remote[uuid] = answer.value!));
    return later(saved);
  });
  await startSession(user('new'), 'token');
  expect(remote).toEqual({ a: 40 });
  expect(state().pending.axis).toEqual({ b: { op: 'fill', rejected: true } });
  expect(state().answers.b.value).toBe(-10);
});

it('sends an edit made while the previous one was in flight', async () => {
  acceptBulk();
  await startSession(user('new'), 'token');
  const first = state().saveAnswer('a', { value: 1 });
  const second = state().saveAnswer('a', { value: 2 });
  await Promise.all([first, second]);
  expect(remote.a).toBe(2);
  expect(state().pending.axis).toEqual({});
});

it('does not hand the answers of one account to another', async () => {
  acceptBulk();
  await startSession(user('first'), 'token');
  useAuthStore.getState().expireSession();
  expect(state().answers.a.value).toBe(40);
  remote = {};
  await startSession(user('second'), 'token');
  expect(state().answers).toEqual({});
  expect(remote).toEqual({});
});

it('clears the account answers on sign out once they are saved', async () => {
  acceptBulk();
  await startSession(user('new'), 'token');
  await useAuthStore.getState().logout();
  expect(state().answers).toEqual({});
  expect(state().answersOwner).toBeNull();
});

it('only ends the session when the server rejects it, and loads the questionnaire either way', async () => {
  acceptBulk();
  await startSession(user('new'), 'token');
  const reopen = async () => {
    useAuthStore.setState({ accessToken: null });
    state().resetStructure();
    await state().fetchAllData();
  };
  vi.mocked(refreshAuthTokenAction).mockResolvedValue({ success: false, reason: 'unavailable' });
  await reopen();
  expect(useAuthStore.getState().isAuthenticated).toBe(true);
  expect(state()).toMatchObject({ isInitialized: true, answersError: true });

  vi.mocked(refreshAuthTokenAction).mockResolvedValue({ success: false, reason: 'unauthorized' });
  await reopen();
  expect(useAuthStore.getState().isAuthenticated).toBe(false);
  expect(state()).toMatchObject({ isInitialized: true, answersError: false, structureError: null });
  expect(state().answers.a.value).toBe(40);
});
