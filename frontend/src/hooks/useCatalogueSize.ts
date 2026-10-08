'use client';

import { useEffect, useState } from 'react';
import { useLocale } from 'next-intl';
import { ConnectedService } from '@/lib/client/services/ConnectedService';
import { cachedRead } from '@/lib/read-cache';
import { requestScope } from '@/lib/catalog';

/**
 * Number of published catalogue entities, used to describe the comparison while it runs.
 * The count is a cached, one-row read; it never delays or replaces the affinity request.
 */
export function useCatalogueSize() {
  const locale = useLocale();
  const [size, setSize] = useState<number>();
  useEffect(() => {
    let active = true;
    const key = `${requestScope(locale)}:entities:size`;
    cachedRead(key, () => ConnectedService.entitiesList({ limit: 1 }))
      .then(page => {
        if (active) setSize(page.count);
      })
      .catch(() => {
        if (active) setSize(undefined);
      });
    return () => {
      active = false;
    };
  }, [locale]);
  return size;
}
