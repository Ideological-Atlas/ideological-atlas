'use server';

import { cookies } from 'next/headers';
import { AuthService } from '@/lib/client/services/AuthService';
import { ApiError } from '@/lib/client/core/ApiError';
import { OpenAPI } from '@/lib/client/core/OpenAPI';
import { env } from '@/env';
import { clearAuthCookies, renewAccessToken, setAuthCookies } from '@/lib/session';
import type { LoginSchema, RegisterSchema } from '@/lib/schemas/auth';

OpenAPI.BASE = env.NEXT_PUBLIC_API_BASE_URL;
OpenAPI.VERSION = env.NEXT_PUBLIC_API_VERSION;

const API_TIMEOUT_MS = 25_000;

export async function loginAction(data: LoginSchema) {
  OpenAPI.BASE = env.NEXT_PUBLIC_API_BASE_URL;

  try {
    const response = await AuthService.tokenLoginCreate(data);
    await setAuthCookies(response.access, response.refresh);

    return {
      success: true,
      user: response.user,
      access: response.access,
    };
  } catch (error: unknown) {
    console.error('Login failed:', error instanceof ApiError ? error.status : 'network');
    const rejected = error instanceof ApiError && [400, 401, 403].includes(error.status);
    return { success: false, error: rejected ? 'invalid_credentials' : 'login_error' } as const;
  }
}

export async function registerAction(data: RegisterSchema) {
  OpenAPI.BASE = env.NEXT_PUBLIC_API_BASE_URL;

  try {
    const response = await AuthService.registerCreate({
      email: data.email,
      password: data.password,
    });
    await setAuthCookies(response.access, response.refresh);

    return {
      success: true,
      user: response.user,
      access: response.access,
    };
  } catch (error: unknown) {
    console.error('Registration failed:', error instanceof ApiError ? error.status : 'network');
    let errorBody: unknown = null;
    if (error instanceof ApiError) {
      errorBody = error.body;
    }
    return { success: false, errorBody };
  }
}

export async function googleLoginAction(token: string) {
  OpenAPI.BASE = env.NEXT_PUBLIC_API_BASE_URL;

  try {
    const response = await AuthService.loginGoogleCreate({ token });
    await setAuthCookies(response.access, response.refresh);

    return {
      success: true,
      user: response.user,
      access: response.access,
    };
  } catch (error: unknown) {
    console.error('Google login failed:', error instanceof ApiError ? error.status : 'network');
    return { success: false };
  }
}

export async function logoutAction() {
  await clearAuthCookies();
  return { success: true };
}

/**
 * The refresh token never leaves its httpOnly cookie. Only an explicit rejection ends the session:
 * an unreachable or failing API says nothing about whether it is still valid.
 */
export async function refreshAuthTokenAction(): Promise<
  { success: true; access: string } | { success: false; reason: 'unauthorized' | 'unavailable' }
> {
  const access = await renewAccessToken();
  if (access.status === 'ok') return { success: true, access: access.token };
  return { success: false, reason: access.status };
}

export async function changePasswordAction(data: {
  currentPassword?: string;
  newPassword: string;
  locale: string;
}): Promise<{ success: true; access: string } | { success: false; errorBody: Record<string, string[]> | null }> {
  const send = (token: string) =>
    fetch(`${env.NEXT_PUBLIC_API_BASE_URL}/api/me/password/`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        'Accept-Language': data.locale,
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        ...(data.currentPassword ? { current_password: data.currentPassword } : {}),
        new_password: data.newPassword,
      }),
      signal: AbortSignal.timeout(API_TIMEOUT_MS),
    });

  try {
    const cookieStore = await cookies();
    let token = cookieStore.get('access_token')?.value;
    let response = token ? await send(token) : undefined;
    if (!response || response.status === 401) {
      const renewed = await renewAccessToken();
      if (renewed.status !== 'ok') return { success: false, errorBody: null };
      token = renewed.token;
      response = await send(token);
    }
    const body = await response.json().catch(() => null);
    if (!response.ok) return { success: false, errorBody: response.status === 400 ? body : null };
    // Changing the password revokes every session, this one included, unless the new pair is kept.
    await setAuthCookies(body.access, body.refresh);
    return { success: true, access: body.access };
  } catch (error) {
    console.error('Password change failed:', error instanceof Error ? error.name : 'unknown');
    return { success: false, errorBody: null };
  }
}
