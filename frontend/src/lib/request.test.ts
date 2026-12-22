import { toast } from 'sonner';
import { afterEach, expect, it, vi } from 'vitest';
import { request, REQUEST_TIMEOUT_MS } from '@/lib/client/core/request';
import { OpenAPI } from '@/lib/client/core/OpenAPI';
import { refreshAuthTokenClean, type RefreshResult } from '@/lib/client/auth/clean-actions';

function deferred<T = void>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(done => {
    resolve = done;
  });
  return { promise, resolve };
}

vi.mock('@/lib/client/auth/clean-actions', () => ({ refreshAuthTokenClean: vi.fn() }));
vi.mock('sonner', () => ({ toast: { error: vi.fn() } }));
afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
  vi.clearAllMocks();
});

it('rejects a server-side 401 without refreshing browser state', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue(
      new Response('{"detail":"Unauthorized"}', {
        status: 401,
        headers: { 'Content-Type': 'application/json' },
      }),
    ),
  );
  await expect(request(OpenAPI, { method: 'POST', url: '/api/token/login/' })).rejects.toMatchObject({ status: 401 });
  expect(refreshAuthTokenClean).not.toHaveBeenCalled();
});

it('silences expected cancellation while a fetch is pending', async () => {
  vi.stubGlobal('window', {});
  const started = deferred();
  vi.stubGlobal(
    'fetch',
    vi.fn(
      (_url, options) =>
        new Promise((_resolve, reject) => {
          options.signal.addEventListener('abort', () => reject(options.signal.reason));
          started.resolve();
        }),
    ),
  );
  const pending = request(OpenAPI, { method: 'GET', url: '/api/profiles/test/' });
  const rejected = expect(pending).rejects.toMatchObject({ name: 'CancelError' });
  await started.promise;
  pending.cancel();
  await rejected;
  await new Promise(resolve => setTimeout(resolve, 0));
  expect(toast.error).not.toHaveBeenCalled();
});

it('propagates a failed response body rather than returning empty success', async () => {
  const response = new Response('', { headers: { 'Content-Type': 'application/json' } });
  vi.spyOn(response, 'json').mockRejectedValue(new DOMException('Body aborted', 'AbortError'));
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response));
  await expect(request(OpenAPI, { method: 'GET', url: '/api/profiles/test/' })).rejects.toMatchObject({
    name: 'AbortError',
  });
});

it('bounds a stalled response body and aborts the network request', async () => {
  vi.useFakeTimers();
  let signal: AbortSignal | undefined;
  const started = deferred();
  vi.stubGlobal(
    'fetch',
    vi.fn((_url, options) => {
      signal = options.signal;
      const response = new Response('', { headers: { 'Content-Type': 'application/json' } });
      vi.spyOn(response, 'json').mockImplementation(() => {
        started.resolve();
        return new Promise((_resolve, reject) => signal!.addEventListener('abort', () => reject(signal!.reason)));
      });
      return Promise.resolve(response);
    }),
  );
  const pending = request(OpenAPI, { method: 'GET', url: '/api/profiles/test/' });
  const rejected = expect(pending).rejects.toThrow('The request is taking too long');
  await started.promise;
  await vi.advanceTimersByTimeAsync(REQUEST_TIMEOUT_MS);
  await rejected;
  expect(signal?.aborted).toBe(true);
});

it('does not restart a cancelled request after session refresh', async () => {
  vi.stubGlobal('window', {});
  const refresh = deferred<RefreshResult>();
  const refreshing = deferred();
  vi.mocked(refreshAuthTokenClean).mockImplementation(() => {
    refreshing.resolve();
    return refresh.promise;
  });
  const fetch = vi.fn().mockResolvedValue(new Response('', { status: 401 }));
  vi.stubGlobal('fetch', fetch);
  const pending = request(OpenAPI, { method: 'GET', url: '/api/profiles/test/' });
  const rejected = expect(pending).rejects.toMatchObject({ name: 'CancelError' });
  await refreshing.promise;
  pending.cancel();
  refresh.resolve({ success: true });
  await rejected;
  await new Promise(resolve => setTimeout(resolve, 0));
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(toast.error).not.toHaveBeenCalled();
});

it('reports an unreachable session refresh as a connection problem', async () => {
  vi.stubGlobal('window', {});
  vi.mocked(refreshAuthTokenClean).mockResolvedValue({ success: false, reason: 'unavailable' });
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('{}', { status: 401 })));
  await expect(request(OpenAPI, { method: 'GET', url: '/api/me/' })).rejects.toThrow('cannot be reached');
  expect(toast.error).toHaveBeenCalledTimes(1);
});

it('leaves silent requests to their caller', async () => {
  vi.stubGlobal('window', {});
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('{}', { status: 503 })));
  await expect(request(OpenAPI, { method: 'PUT', url: '/api/answers/bulk/', silent: true })).rejects.toMatchObject({
    status: 503,
  });
  expect(toast.error).not.toHaveBeenCalled();
});
