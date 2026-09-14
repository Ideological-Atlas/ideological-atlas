import { afterEach, describe, expect, it, vi } from 'vitest';
import { cachedRead, clearReadCache } from './read-cache';

afterEach(() => {
  clearReadCache();
  vi.useRealTimers();
});
describe('bounded read cache', () => {
  it('shares pending requests and expires from request start', async () => {
    vi.useFakeTimers();
    const load = vi.fn(async () => 'catalog');
    await Promise.all([cachedRead('es:user-a', load), cachedRead('es:user-a', load)]);
    expect(load).toHaveBeenCalledTimes(1);
    await cachedRead('en:user-a', load);
    await cachedRead('es:user-b', load);
    expect(load).toHaveBeenCalledTimes(3);
    vi.advanceTimersByTime(30_001);
    await cachedRead('es:user-a', load);
    expect(load).toHaveBeenCalledTimes(4);
  });

  it('retries a failed request', async () => {
    const load = vi.fn().mockRejectedValueOnce(new Error('offline')).mockResolvedValueOnce('ok');
    await expect(cachedRead('catalog', load)).rejects.toThrow('offline');
    await expect(cachedRead('catalog', load)).resolves.toBe('ok');
    expect(load).toHaveBeenCalledTimes(2);
  });
});
