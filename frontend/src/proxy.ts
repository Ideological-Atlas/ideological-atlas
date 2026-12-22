import createMiddleware from 'next-intl/middleware';
import { NextRequest, NextResponse } from 'next/server';
import { ROUTES_CONFIG, ROLES, DEFAULT_LOGIN_REDIRECT, DEFAULT_AUTH_REDIRECT } from './routes';

// Every page declares its own `hreflang` links: entity and comparison pages have a different
// address in each language, which the middleware cannot know.
const intlConfig = {
  locales: ['es', 'en'],
  defaultLocale: 'es',
  localePrefix: 'always',
  alternateLinks: false,
} as const;

const intlMiddleware = createMiddleware(intlConfig);
const publicIntlMiddleware = createMiddleware({ ...intlConfig, localeCookie: false });

/** Pages that are the same for every visitor, so the CDN can share them. */
const SHARED_PAGES =
  /^\/(?:(?:about|features|contribute|encyclopedia|encyclopedia\/index|compare|test-politico|political-test)|legal\/[^/]+|(?:entities|compare)\/[^/]+(?:\/opengraph-image[^/]*)?)?$/;

export const isSharedPage = (pathnameWithoutLocale: string): boolean => SHARED_PAGES.test(pathnameWithoutLocale);

export default function proxy(request: NextRequest) {
  const host = request.headers.get('x-forwarded-host') ?? request.headers.get('host') ?? '';
  if (host.startsWith('www.')) {
    const { pathname, search } = request.nextUrl;
    return NextResponse.redirect(`https://${host.slice('www.'.length)}${pathname}${search}`, 308);
  }

  const token = request.cookies.get('access_token')?.value;

  const { pathname } = request.nextUrl;
  const pathnameWithoutLocale = pathname.replace(/^\/(es|en)(?=\/|$)/, '') || '/';

  const routeRole =
    Object.entries(ROUTES_CONFIG).find(
      ([route]) => pathnameWithoutLocale === route || (route !== '/' && pathnameWithoutLocale.startsWith(`${route}/`)),
    )?.[1] ?? ROLES.PUBLIC;

  if (routeRole === ROLES.GUEST && token) {
    const locale = request.nextUrl.pathname.split('/')[1] || 'es';
    return NextResponse.redirect(new URL(`/${locale}${DEFAULT_LOGIN_REDIRECT}`, request.url));
  }

  if (routeRole === ROLES.PROTECTED && !token) {
    const locale = request.nextUrl.pathname.split('/')[1] || 'es';
    return NextResponse.redirect(new URL(`/${locale}${DEFAULT_AUTH_REDIRECT}`, request.url));
  }

  if (
    /^\/(es|en)(\/|$)/.test(pathname) &&
    isSharedPage(pathnameWithoutLocale) &&
    ['GET', 'HEAD'].includes(request.method)
  ) {
    // Do not set Cache-Control here: OpenNext reads `s-maxage` as the age limit of the static
    // page, so any value shorter than the time since the build turns into `s-maxage=1`.
    const response = publicIntlMiddleware(request);
    response.headers.delete('set-cookie');
    return response;
  }
  return intlMiddleware(request);
}

export const config = {
  matcher: ['/((?!api|_next|_vercel|.*\\..*).*)'],
};
