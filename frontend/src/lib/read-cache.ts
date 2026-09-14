type Entry = { expires: number; promise: Promise<unknown> };
const entries = new Map<string, Entry>();
export const READ_CACHE_MS = 30_000;

/** Deduplicate pending reads; slow requests never extend the freshness window. */
export function cachedRead<T>(key: string, load: () => PromiseLike<T>, ttl = READ_CACHE_MS): Promise<T> {
  const existing = entries.get(key);
  if (existing && existing.expires > Date.now()) return existing.promise as Promise<T>;
  const entry: Entry = { expires: Date.now() + ttl, promise: Promise.resolve().then(load) };
  entries.delete(key);
  entries.set(key, entry);
  if (entries.size > 128) entries.delete(entries.keys().next().value!);
  entry.promise.catch(() => {
    if (entries.get(key) === entry) entries.delete(key);
  });
  return entry.promise as Promise<T>;
}

export function clearReadCache() {
  entries.clear();
}
