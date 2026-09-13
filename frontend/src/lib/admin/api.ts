import { cookies } from 'next/headers';

import { env } from '@/env';

export type AdminRow = Record<string, unknown>;

export async function adminFetch<T>(path: string, init?: { method?: string; body?: unknown }): Promise<T> {
  const cookieStore = await cookies();
  const token = cookieStore.get('access_token')?.value;

  const response = await fetch(`${env.NEXT_PUBLIC_API_BASE_URL}${path}`, {
    method: init?.method ?? 'GET',
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: init?.body === undefined ? undefined : JSON.stringify(init.body),
    cache: 'no-store',
  });

  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`Admin API ${response.status}: ${detail}`);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export async function fetchCurrentUser(): Promise<AdminRow | null> {
  try {
    return await adminFetch<AdminRow>('/api/me/');
  } catch {
    return null;
  }
}
