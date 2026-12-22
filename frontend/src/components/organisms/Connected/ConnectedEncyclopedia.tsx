'use client';

import { Suspense, useRef, useState } from 'react';
import { useCatalogueFacets } from '@/hooks/features/useCatalogueFacets';
import { useCataloguePage } from '@/hooks/features/useCataloguePage';
import { useCatalogueQuery } from '@/hooks/features/useCatalogueQuery';
import { EMPTY_QUERY } from '@/lib/catalogue-query';
import type { EntityPage } from '@/lib/client/models/EntityPage';
import { EncyclopediaView } from './EncyclopediaView';
import { QuickView } from './EntityQuickView';

const NO_FACETS = { values: {}, labels: {} };
const ignore = () => {};

/** The first page is part of the HTML; the address of the visitor is only known in the browser. */
export function ConnectedEncyclopedia({ initial }: { initial?: EntityPage }) {
  return (
    <Suspense
      fallback={
        <EncyclopediaView
          query={EMPTY_QUERY}
          draft=""
          facets={NO_FACETS}
          data={initial}
          loading={!initial}
          failed={false}
          onType={ignore}
          onFilter={ignore}
          onClear={ignore}
          onPage={ignore}
          onOpen={ignore}
          onRetry={ignore}
        />
      }
    >
      <Encyclopedia initial={initial} />
    </Suspense>
  );
}

function Encyclopedia({ initial }: { initial?: EntityPage }) {
  const { query, draft, type, change, clear } = useCatalogueQuery();
  const { data, loading, failed, retry } = useCataloguePage(query, initial);
  const facets = useCatalogueFacets();
  const [selected, setSelected] = useState<string>();
  const results = useRef<HTMLDivElement>(null);
  return (
    <>
      {selected && <QuickView uuid={selected} close={() => setSelected(undefined)} />}
      <EncyclopediaView
        query={query}
        draft={draft}
        facets={facets}
        data={data}
        loading={loading}
        failed={failed}
        resultsRef={results}
        onType={type}
        onFilter={(filter, value) => change({ [filter]: value })}
        onClear={clear}
        onPage={page => {
          change({ page });
          results.current?.focus({ preventScroll: true });
          results.current?.scrollIntoView();
        }}
        onOpen={setSelected}
        onRetry={retry}
      />
    </>
  );
}
