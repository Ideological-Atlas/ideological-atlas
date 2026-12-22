import { cookies } from 'next/headers';
import { env } from '@/env';
import type { Me } from '@/lib/client/models/Me';

/** The signed-in user, or why it is unknown: an expired token can still be renewed. */
export async function fetchCurrentUser(): Promise<Me | 'expired' | 'unavailable'> {
  const token = (await cookies()).get('access_token')?.value;
  if (!token) return 'expired';
  try {
    const response = await fetch(`${env.NEXT_PUBLIC_API_BASE_URL}/api/me/`, {
      headers: { Authorization: `Bearer ${token}` },
      cache: 'no-store',
      signal: AbortSignal.timeout(20_000),
    });
    if (response.status === 401) return 'expired';
    return response.ok ? ((await response.json()) as Me) : 'unavailable';
  } catch {
    return 'unavailable';
  }
}
