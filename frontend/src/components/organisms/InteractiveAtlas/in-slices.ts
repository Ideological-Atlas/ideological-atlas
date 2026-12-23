/** Work that can stop at each `yield`, so that nothing else on the page has to wait for all of it. */
export type Steps<T> = Generator<void, T>;

const SLICE_MS = 8;

/** Let the browser attend everything it has pending: clicks, navigation and painting go first. */
function pause() {
  const { scheduler } = globalThis as {
    scheduler?: { postTask?: (task: () => void, options: { priority: string }) => Promise<void> };
  };
  if (scheduler?.postTask) return scheduler.postTask(() => undefined, { priority: 'background' });
  return new Promise<void>(resolve => setTimeout(resolve, 0));
}

/** Complete the steps a few milliseconds at a time. Rejects as soon as the signal is aborted. */
export async function inSlices<T>(steps: Steps<T>, signal: AbortSignal): Promise<T> {
  let start = performance.now();
  for (;;) {
    signal.throwIfAborted();
    const step = steps.next();
    if (step.done) return step.value;
    if (performance.now() - start >= SLICE_MS) {
      await pause();
      start = performance.now();
    }
  }
}

/** Wait until the page has loaded and has nothing better to do. */
export async function pageIsIdle(signal: AbortSignal) {
  if (document.readyState !== 'complete')
    await new Promise(resolve => window.addEventListener('load', resolve, { once: true, signal }));
  await new Promise<void>(resolve => {
    if ('requestIdleCallback' in window) window.requestIdleCallback(() => resolve(), { timeout: 2000 });
    else setTimeout(resolve, 200);
  });
}
