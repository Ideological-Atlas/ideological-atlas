'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { usePathname, useSearchParams } from 'next/navigation';
import { catalogueSearch, EMPTY_QUERY, parseCatalogueQuery, type CatalogueQuery } from '@/lib/catalogue-query';

const TYPING_PAUSE_MS = 250;

/**
 * The address is the only state: Back, a reload and a shared link show the same list. The text
 * being typed is kept apart until there is a pause, and does not add an entry per letter.
 */
export function useCatalogueQuery() {
  const pathname = usePathname();
  const query = parseCatalogueQuery(useSearchParams());
  const [draft, setDraft] = useState(query.q);
  const [appliedText, setAppliedText] = useState(query.q);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);

  if (query.q !== appliedText) {
    setAppliedText(query.q);
    if (query.q !== draft.trim()) setDraft(query.q);
  }

  useEffect(() => () => clearTimeout(timer.current), []);

  const change = useCallback(
    (changes: Partial<CatalogueQuery>, history: 'push' | 'replace' = 'push') => {
      clearTimeout(timer.current);
      // Read again: several changes can happen before React renders.
      const current = parseCatalogueQuery(new URLSearchParams(window.location.search));
      const url = `${pathname}${catalogueSearch({ ...current, page: 1, ...changes })}`;
      if (history === 'push') window.history.pushState(null, '', url);
      else window.history.replaceState(null, '', url);
    },
    [pathname],
  );

  const type = useCallback(
    (text: string) => {
      setDraft(text);
      clearTimeout(timer.current);
      timer.current = setTimeout(() => change({ q: text.trim() }, 'replace'), TYPING_PAUSE_MS);
    },
    [change],
  );

  const clear = useCallback(() => {
    setDraft('');
    change(EMPTY_QUERY);
  }, [change]);

  return { query, draft, type, change, clear };
}
