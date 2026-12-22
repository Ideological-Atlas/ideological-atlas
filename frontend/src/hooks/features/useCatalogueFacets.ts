'use client';

import { useEffect, useState } from 'react';
import { useLocale } from 'next-intl';
import { ConnectedService } from '@/lib/client/services/ConnectedService';

/** Values of the catalogue filters. Without them the search still works. */
export function useCatalogueFacets() {
  const locale = useLocale();
  const [values, setValues] = useState<Record<string, string[]>>({});
  const [labels, setLabels] = useState<Record<string, string>>({});
  useEffect(() => {
    let active = true;
    const requests = [ConnectedService.entityFacets(), ConnectedService.entityFacetLabels()] as const;
    requests[0].then(data => active && setValues(data)).catch(() => {});
    requests[1].then(data => active && setLabels(data)).catch(() => {});
    return () => {
      active = false;
      requests.forEach(request => request.cancel());
    };
  }, [locale]);
  return { values, labels };
}
