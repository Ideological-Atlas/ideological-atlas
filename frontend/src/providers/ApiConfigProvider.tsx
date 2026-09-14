'use client';

import { useLocale } from 'next-intl';
import { configureOpenAPI } from '@/lib/api-config';

interface ApiConfigProviderProps {
  children: React.ReactNode;
}

export function ApiConfigProvider({ children }: ApiConfigProviderProps) {
  const locale = useLocale();
  if (typeof window !== 'undefined') configureOpenAPI(locale);
  return <>{children}</>;
}
