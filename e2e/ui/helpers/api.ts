import { expect } from '@playwright/test';

export const API_BASE_URL = (process.env.E2E_API_BASE_URL ?? 'http://localhost:3141').replace(
  /\/$/,
  '',
);
export const MAILPIT_URL = (process.env.E2E_MAILPIT_URL ?? 'http://localhost:8025').replace(/\/$/, '');

export type Credentials = { email: string; password: string; token: string };

export function uniqueEmail(prefix: string): string {
  return `${prefix}-${Math.random().toString(36).slice(2, 12)}@example.com`;
}

export async function api<T>(
  path: string,
  options: { method?: string; body?: unknown; token?: string } = {},
): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: options.method ?? 'GET',
    headers: {
      'Content-Type': 'application/json',
      ...(options.token ? { Authorization: `Bearer ${options.token}` } : {}),
    },
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  });

  if (!response.ok) {
    throw new Error(`API ${options.method ?? 'GET'} ${path} → ${response.status}: ${await response.text()}`);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export async function waitForEmailToken(recipient: string, marker: string): Promise<string> {
  const deadline = Date.now() + 30_000;

  while (Date.now() < deadline) {
    const response = await fetch(`${MAILPIT_URL}/api/v1/messages`);
    const payload = (await response.json()) as { messages?: { ID: string; To?: unknown }[] };
    const message = payload.messages?.find(candidate =>
      JSON.stringify(candidate.To ?? '').toLowerCase().includes(recipient.toLowerCase()),
    );

    if (message) {
      const detailResponse = await fetch(`${MAILPIT_URL}/api/v1/message/${message.ID}`);
      const detail = (await detailResponse.json()) as { HTML?: string; Text?: string };
      const body = detail.HTML ?? detail.Text ?? '';
      const index = body.indexOf(marker);
      if (index >= 0) {
        const rest = body.slice(index + marker.length);
        return rest.split(/["'<\s]/)[0].trim();
      }
    }

    await new Promise(resolve => setTimeout(resolve, 500));
  }

  throw new Error(`No email with '${marker}' found for ${recipient}`);
}

export async function registerAndVerify(prefix: string): Promise<Credentials> {
  const email = uniqueEmail(prefix);
  const password = 'Sup3rSecret!';

  const registered = await api<{ access: string }>('/api/register/', {
    method: 'POST',
    body: { email, password },
  });

  const token = await waitForEmailToken(email, '/verify/');
  await api(`/api/users/verify/${token}/`, { method: 'PATCH' });

  await expect(async () => {
    const session = await api<{ user: { is_verified: boolean } }>('/api/token/login/', {
      method: 'POST',
      body: { username: email, password },
    });
    if (!session.user.is_verified) {
      throw new Error('The user is not verified yet');
    }
  }).toPass({ timeout: 15_000 });

  const session = await api<{ access: string }>('/api/token/login/', {
    method: 'POST',
    body: { username: email, password },
  });

  return { email, password, token: session.access };
}

export async function firstAxis(): Promise<{ axisUuid: string; sectionUuid: string }> {
  const complexities = await api<{ results: { uuid: string }[] }>('/api/structure/complexities/');
  const complexityUuid = complexities.results[0].uuid;

  const sections = await api<{ results: { uuid: string }[] }>(
    `/api/structure/sections/${complexityUuid}/`,
  );
  const sectionUuid = sections.results[0].uuid;

  const axes = await api<{ results: { uuid: string }[] }>(
    `/api/structure/sections/${sectionUuid}/axes/`,
  );

  return { axisUuid: axes.results[0].uuid, sectionUuid };
}

export async function firstIdeologyUuid(): Promise<string> {
  const listing = await api<{ results: { uuid: string }[] }>('/api/ideologies/');
  return listing.results[0].uuid;
}

export async function firstIdeology(): Promise<{ uuid: string; name: string }> {
  const listing = await api<{ results: { uuid: string; name: string }[] }>('/api/ideologies/');
  return { uuid: listing.results[0].uuid, name: listing.results[0].name };
}
