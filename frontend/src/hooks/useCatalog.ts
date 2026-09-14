import { useEffect, useState } from 'react';
import { useLocale } from 'next-intl';
import { useAuthStore } from '@/store/useAuthStore';
import { loadCatalog } from '@/lib/catalog';
import type { IdeologyList } from '@/lib/client/models/IdeologyList';

export function useCatalog() {
  const locale = useLocale();
  const user = useAuthStore(s => s.user?.uuid);
  const [attempt, setAttempt] = useState(0);
  const key = `${locale}:${user}:${attempt}`;
  const [result, setResult] = useState<{ key: string; items: IdeologyList[]; error: boolean }>();
  useEffect(() => {
    let active = true;
    loadCatalog(locale)
      .then(items => {
        if (active) setResult({ key, items, error: false });
      })
      .catch(() => {
        if (active) setResult({ key, items: [], error: true });
      });
    return () => {
      active = false;
    };
  }, [locale, key]);
  const current = result?.key === key ? result : undefined;
  return {
    ideologies: current?.items ?? [],
    isLoading: !current,
    error: current?.error ?? false,
    retry: () => setAttempt(value => value + 1),
  };
}
