import { cookies } from 'next/headers';
import { NextResponse, type NextRequest } from 'next/server';

import { env } from '@/env';

async function proxy(request: NextRequest, path: string[]): Promise<NextResponse> {
  const cookieStore = await cookies();
  const token = cookieStore.get('access_token')?.value;
  const search = request.nextUrl.search;
  const suffix = path.join('/');
  const target = `${env.NEXT_PUBLIC_API_BASE_URL}/api/admin/${suffix ? `${suffix}/` : ''}${search}`;

  const hasBody = !['GET', 'HEAD'].includes(request.method);
  const response = await fetch(target, {
    method: request.method,
    headers: {
      'Content-Type': 'application/json',
      'Accept-Language': request.headers.get('accept-language') ?? 'es',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: hasBody ? await request.text() : undefined,
    cache: 'no-store',
  });

  const body = await response.text();
  return new NextResponse(body, {
    status: response.status,
    headers: {
      'Content-Type': response.headers.get('content-type') ?? 'application/json',
      'Cache-Control': 'private, no-store',
      ...(response.headers.get('content-disposition')
        ? { 'Content-Disposition': response.headers.get('content-disposition')! }
        : {}),
    },
  });
}

type RouteContext = { params: Promise<{ path: string[] }> };

export async function GET(request: NextRequest, context: RouteContext): Promise<NextResponse> {
  return proxy(request, (await context.params).path);
}

export async function POST(request: NextRequest, context: RouteContext): Promise<NextResponse> {
  return proxy(request, (await context.params).path);
}

export async function PUT(request: NextRequest, context: RouteContext): Promise<NextResponse> {
  return proxy(request, (await context.params).path);
}

export async function PATCH(request: NextRequest, context: RouteContext): Promise<NextResponse> {
  return proxy(request, (await context.params).path);
}

export async function DELETE(request: NextRequest, context: RouteContext): Promise<NextResponse> {
  return proxy(request, (await context.params).path);
}
