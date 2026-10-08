import { useEffect, useState } from 'react';
import { useLocale } from 'next-intl';
import { useAuthStore } from '@/store/useAuthStore';
import { loadCatalog, loadIdeologyPage, type IdeologyPageQuery } from '@/lib/catalog';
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
  }, [key, locale]);
  const current = result?.key === key ? result : undefined;
  return {
    ideologies: current?.items ?? [],
    isLoading: !current,
    error: current?.error ?? false,
    retry: () => setAttempt(value => value + 1),
  };
}

export function useCatalogPage(query: IdeologyPageQuery) {
  const locale = useLocale();
  const user = useAuthStore(s => s.user?.uuid);
  const isAuthenticated = useAuthStore(s => s.isAuthenticated);
  const [attempt, setAttempt] = useState(0);
  const queryKey = JSON.stringify(query);
  const key = `${locale}:${user}:${isAuthenticated}:${queryKey}:${attempt}`;
  const [result, setResult] = useState<{
    key: string;
    page: { count: number; results: IdeologyList[] };
    error: boolean;
  }>();
  useEffect(() => {
    let active = true;
    loadIdeologyPage(locale, query)
      .then(page => {
        if (active) setResult({ key, page, error: false });
      })
      .catch(() => {
        if (active) setResult({ key, page: { count: 0, results: [] }, error: true });
      });
    return () => {
      active = false;
    };
  }, [key, locale, query]);
  const current = result?.key === key ? result : undefined;
  return {
    ideologies: current?.page.results ?? [],
    total: current?.page.count ?? 0,
    isLoading: !current,
    error: current?.error ?? false,
    retry: () => setAttempt(value => value + 1),
  };
}
