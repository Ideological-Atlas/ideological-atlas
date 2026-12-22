import { cookies } from 'next/headers';
import { NextResponse, type NextRequest } from 'next/server';

import { env } from '@/env';
import { renewAccessToken } from '@/lib/session';

// A little under the limit of the function that runs this route.
const TIMEOUT_MS = 28_000;

type RouteContext = { params: Promise<{ path: string[] }> };

async function proxy(request: NextRequest, { params }: RouteContext): Promise<NextResponse> {
  const path = (await params).path.map(encodeURIComponent).join('/');
  const target = `${env.NEXT_PUBLIC_API_BASE_URL}/api/admin/${path}/${request.nextUrl.search}`;
  const body = ['GET', 'HEAD'].includes(request.method) ? undefined : await request.text();
  const signal = AbortSignal.timeout(TIMEOUT_MS);
  const send = (token?: string) =>
    fetch(target, {
      method: request.method,
      headers: {
        'Content-Type': 'application/json',
        'Accept-Language': request.headers.get('accept-language') ?? 'es',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: body || undefined,
      cache: 'no-store',
      signal,
    });

  try {
    let response = await send((await cookies()).get('access_token')?.value);
    if (response.status === 401) {
      const renewed = await renewAccessToken();
      if (renewed.status === 'ok') response = await send(renewed.token);
    }
    const disposition = response.headers.get('content-disposition');
    return new NextResponse(response.status === 204 ? null : await response.text(), {
      status: response.status,
      headers: {
        'Content-Type': response.headers.get('content-type') ?? 'application/json',
        'Cache-Control': 'private, no-store',
        ...(disposition ? { 'Content-Disposition': disposition } : {}),
      },
    });
  } catch (error) {
    console.error('Admin API unavailable:', error instanceof Error ? error.name : 'unknown');
    return NextResponse.json({}, { status: 504 });
  }
}

export { proxy as GET, proxy as POST, proxy as PUT, proxy as PATCH, proxy as DELETE };
