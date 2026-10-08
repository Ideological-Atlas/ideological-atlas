'use client';

export type AdminRow = Record<string, unknown>;

export type AdminPage = {
  count: number;
  results: AdminRow[];
};

export type AdminOption = { value: string | number; label: string };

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
      ...(init?.language ? { 'Accept-Language': init.language } : {}),
    },
    body: init?.body === undefined ? undefined : JSON.stringify(init.body),
  });

  if (!response.ok) {
    throw new Error(`Error ${response.status}: ${await response.text()}`);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export async function fetchResourceRows(resource: string, limit = 200): Promise<AdminPage> {
  return adminRequest<AdminPage>(`${resource}/?limit=${limit}`);
}

export async function fetchResourceOptions(resource: string): Promise<AdminOption[]> {
  const response = await adminRequest<AdminPage>(`${resource}/?limit=500`);
  return response.results.map(row => ({
    value: (row.uuid ?? row.id) as string | number,
    label: String(row.name ?? row.uuid ?? row.id),
  }));
}
