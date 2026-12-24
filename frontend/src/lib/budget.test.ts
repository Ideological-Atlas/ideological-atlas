import { beforeEach, afterEach, expect, it, vi } from 'vitest';

const assign = vi.fn();
let leaveIfPaused: (locale: string) => Promise<boolean>;

const answer = (body: unknown, status = 200) =>
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => new Response(JSON.stringify(body), { status })),
  );

beforeEach(async () => {
  vi.resetModules();
  vi.stubGlobal('window', { location: { assign } });
  ({ leaveIfPaused } = await import('./budget'));
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

it('leaves for the budget page in the language of the visitor when the site is paused', async () => {
  answer({ level: 'paused' });
  expect(await leaveIfPaused('en')).toBe(true);
  expect(assign).toHaveBeenCalledWith('/budget/en.html');
});

it('stays when the failure has another cause', async () => {
  answer({ level: 'open' });
  expect(await leaveIfPaused('es')).toBe(false);
  expect(assign).not.toHaveBeenCalled();
});

it('stays when the status is not published', async () => {
  answer({}, 404);
  expect(await leaveIfPaused('es')).toBe(false);
  expect(assign).not.toHaveBeenCalled();
});

it('asks once although many requests fail together', async () => {
  answer({ level: 'open' });
  await Promise.all([leaveIfPaused('es'), leaveIfPaused('es'), leaveIfPaused('es')]);
  expect(fetch).toHaveBeenCalledTimes(1);
});
