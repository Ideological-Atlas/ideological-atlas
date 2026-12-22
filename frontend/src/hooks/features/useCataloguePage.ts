'use client';

import { useCallback, useEffect, useState } from 'react';
import { useLocale } from 'next-intl';
import { CATALOGUE_PAGE_SIZE, catalogueSearch, type CatalogueQuery } from '@/lib/catalogue-query';
import { ConnectedService } from '@/lib/client/services/ConnectedService';
import type { EntityPage } from '@/lib/client/models/EntityPage';

/** Results of a query. The previous ones stay on screen, marked as busy, while the next load. */
export function useCataloguePage(query: CatalogueQuery, initial?: EntityPage) {
  const locale = useLocale();
  const [attempt, setAttempt] = useState(0);
  const key = `${locale}${catalogueSearch(query)}#${attempt}`;
  const [result, setResult] = useState<{ key?: string; data?: EntityPage; failed?: boolean }>({
    key: initial && `${locale}#0`,
    data: initial,
  });
  const settled = result.key === key;

  useEffect(() => {
    if (settled) return;
    let active = true;
    const { q, type, tradition, topic, place, from, to, page } = query;
    const request = ConnectedService.entitiesList({
      search: q,
      offset: (page - 1) * CATALOGUE_PAGE_SIZE,
      limit: CATALOGUE_PAGE_SIZE,
      entityType: type || undefined,
      tradition: tradition || undefined,
      topic: topic || undefined,
      place: place || undefined,
      periodStart: from ? Number(from) : undefined,
      periodEnd: to ? Number(to) : undefined,
    });
    request
      .then(data => active && setResult({ key, data }))
      .catch(() => active && setResult(previous => ({ ...previous, key, failed: true })));
    return () => {
      active = false;
      request.cancel();
    };
    // `key` says everything about the query.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, settled]);

  const retry = useCallback(() => setAttempt(n => n + 1), []);
  return { data: result.data, loading: !settled, failed: settled && Boolean(result.failed), retry };
}
