'use client';

import type { AdminResourceKey } from './config';
import type { AdminRow } from './form';

export type { AdminRow } from './form';
export type AdminPage<T = AdminRow> = { count: number; results: T[] };
export type AdminOption = { value: string | number; label: string };

const PAGE_SIZE = 500;
const TIMEOUT_MS = 32_000;

export class AdminError extends Error {
  constructor(
    readonly status: number,
    message: string,
    /** Messages of each rejected field. */
    readonly fields: Record<string, string[]> = {},
  ) {
    super(message);
  }
}

async function readError(response: Response): Promise<AdminError> {
  const text = await response.text();
  try {
    const { message, detail, ...rest } = JSON.parse(text) as Record<string, unknown>;
    const fields = Object.fromEntries(
      Object.entries(rest).filter((entry): entry is [string, string[]] => Array.isArray(entry[1])),
    );
    const summary = [detail, message].find((value): value is string => typeof value === 'string' && !!value);
    const listed = Object.entries(fields).map(([name, messages]) => `${name}: ${messages.join(' ')}`);
    return new AdminError(response.status, [summary, ...listed].filter(Boolean).join(' · '), fields);
  } catch {
    return new AdminError(response.status, '');
  }
}

/** Calls the API through this site, which adds the session. */
export async function adminRequest<T>(
  path: string,
  init?: { method?: string; body?: unknown; language?: string },
): Promise<T> {
  // Next canonicalizes trailing slashes with a redirect. Request the canonical
  // URL directly so method, body and locale do not depend on redirect handling.
  const canonicalPath = path.replace(/\/(?=\?|$)/, '');
  const response = await fetch(`/api/admin/${canonicalPath}`, {
    method: init?.method ?? 'GET',
    headers: {
      'Content-Type': 'application/json',
      'Accept-Language': init?.language ?? (document.documentElement.lang || 'es'),
    },
    body: init?.body === undefined ? undefined : JSON.stringify(init.body),
    signal: AbortSignal.timeout(TIMEOUT_MS),
  });
  if (!response.ok) throw await readError(response);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

/** Every record of a list, however many pages it takes. */
export async function fetchAll<T = AdminRow>(path: string): Promise<T[]> {
  const rows: T[] = [];
  const separator = path.includes('?') ? '&' : '?';
  for (;;) {
    const page = await adminRequest<AdminPage<T>>(`${path}${separator}limit=${PAGE_SIZE}&offset=${rows.length}`);
    rows.push(...page.results);
    if (!page.results.length || rows.length >= page.count) return rows;
  }
}

export async function fetchOptions(resource: AdminResourceKey): Promise<AdminOption[]> {
  const rows = await fetchAll(`${resource}/`);
  return rows.map(row => ({
    value: (row.uuid ?? row.id) as string | number,
    label: String(row.name ?? row.uuid ?? row.id),
  }));
}
