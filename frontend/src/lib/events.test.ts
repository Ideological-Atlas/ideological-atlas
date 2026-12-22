import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { track } from './events';

const fetch = vi.fn();
beforeEach(() => {
  vi.stubGlobal('window', {});
  vi.stubGlobal('fetch', fetch.mockReset().mockResolvedValue(new Response(null, { status: 204 })));
});
afterEach(() => vi.unstubAllGlobals());

it('sends only the event name', () => {
  vi.stubGlobal('navigator', { doNotTrack: null });
  track('test_started');
  expect(fetch).toHaveBeenCalledTimes(1);
  const [url, init] = fetch.mock.calls[0];
  expect(url).toMatch(/\/api\/events\/$/);
  expect(init).toMatchObject({ method: 'POST', body: '{"name":"test_started"}', credentials: 'omit' });
});

it.each([{ doNotTrack: '1' }, { globalPrivacyControl: true }])('respects %o', signal => {
  vi.stubGlobal('navigator', signal);
  track('test_started');
  expect(fetch).not.toHaveBeenCalled();
});

it('never throws', async () => {
  vi.stubGlobal('navigator', {});
  fetch.mockRejectedValue(new Error('offline'));
  expect(() => track('home_view')).not.toThrow();
  fetch.mockImplementation(() => {
    throw new Error('blocked');
  });
  expect(() => track('home_view')).not.toThrow();
});
