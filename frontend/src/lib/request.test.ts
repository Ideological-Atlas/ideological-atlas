import { afterEach, expect, it, vi } from 'vitest';
import { request } from '@/lib/client/core/request';
import { OpenAPI } from '@/lib/client/core/OpenAPI';
import { refreshAuthTokenClean } from '@/lib/client/auth/clean-actions';

vi.mock('@/lib/client/auth/clean-actions', () => ({ refreshAuthTokenClean: vi.fn() }));
vi.mock('@/store/useAuthStore', () => ({ useAuthStore: { getState: () => ({ logout: vi.fn() }) } }));
afterEach(() => vi.unstubAllGlobals());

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
