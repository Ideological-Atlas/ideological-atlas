export const ROLES = {
  PUBLIC: 'public',
  GUEST: 'guest',
  PROTECTED: 'protected',
} as const;

export const ROUTES_CONFIG: Record<string, (typeof ROLES)[keyof typeof ROLES]> = {
  '/login': ROLES.GUEST,
  '/register': ROLES.GUEST,
  '/forgot-password': ROLES.GUEST,
  '/reset-password': ROLES.GUEST,
  '/verify': ROLES.PUBLIC,
  '/': ROLES.PUBLIC,
  '/profile': ROLES.PROTECTED,
  '/admin': ROLES.PROTECTED,
};

export const DEFAULT_LOGIN_REDIRECT = '/atlas';
export const DEFAULT_AUTH_REDIRECT = '/login';
