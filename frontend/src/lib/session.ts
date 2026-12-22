import { cookies } from 'next/headers';
import { env } from '@/env';

const COOKIE_OPTIONS = {
  httpOnly: true,
  secure: process.env.NODE_ENV === 'production',
  sameSite: 'lax' as const,
  path: '/',
};

export async function setAuthCookies(access: string, refresh: string) {
  const cookieStore = await cookies();
  cookieStore.set('access_token', access, { ...COOKIE_OPTIONS, maxAge: 60 * 60 * 24 });
  cookieStore.set('refresh_token', refresh, { ...COOKIE_OPTIONS, maxAge: 60 * 60 * 24 * 7 });
}

export async function clearAuthCookies() {
  const cookieStore = await cookies();
  cookieStore.delete('access_token');
  cookieStore.delete('refresh_token');
}

/** Exchange the refresh cookie for a new access token. Must run where cookies can be written. */
export async function renewAccessToken(): Promise<
  { status: 'ok'; token: string } | { status: 'unauthorized' | 'unavailable' }
> {
  const refresh = (await cookies()).get('refresh_token')?.value;
  if (!refresh) return { status: 'unauthorized' };
  try {
    const response = await fetch(`${env.NEXT_PUBLIC_API_BASE_URL}/api/token/refresh/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh }),
      signal: AbortSignal.timeout(20_000),
    });
    if (response.status === 401) {
      await clearAuthCookies();
      return { status: 'unauthorized' };
    }
    if (!response.ok) {
      console.error('Token refresh unavailable:', response.status);
      return { status: 'unavailable' };
    }
    const data = (await response.json()) as { access: string; refresh?: string };
    await setAuthCookies(data.access, data.refresh || refresh);
    return { status: 'ok', token: data.access };
  } catch (error) {
    console.error('Token refresh unavailable:', error instanceof Error ? error.name : 'unknown');
    return { status: 'unavailable' };
  }
}
