'use client';

import { Suspense, useEffect, useRef, useState } from 'react';
import { useCatalogueFacets } from '@/hooks/features/useCatalogueFacets';
import { useCataloguePage } from '@/hooks/features/useCataloguePage';
import { useCatalogueQuery } from '@/hooks/features/useCatalogueQuery';
import { EMPTY_QUERY } from '@/lib/catalogue-query';
import type { EntityPage } from '@/lib/client/models/EntityPage';
import { EncyclopediaView } from './EncyclopediaView';
import { QuickView } from './EntityQuickView';

const NO_FACETS = { values: {}, labels: {} };
const ignore = () => {};
const SEARCH = 'input[type="search"]';

/** What someone wrote in the HTML from the server before the page could listen to it. */
function readEarlySearch() {
  // Rendered on the server too when the page is not prepared in advance.
  if (typeof document === 'undefined') return undefined;
  const input = document.querySelector<HTMLInputElement>(`[data-early] ${SEARCH}`);
  return input ? { text: input.value, focused: document.activeElement === input } : undefined;
}

/** The first page is part of the HTML; the address of the visitor is only known in the browser. */
export function ConnectedEncyclopedia({ initial }: { initial?: EntityPage }) {
  return (
    <Suspense
      fallback={
        <div data-early className="contents">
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
        </div>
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
  const [early] = useState(readEarlySearch);
  const root = useRef<HTMLDivElement>(null);
  const results = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (early?.text) type(early.text);
    if (early?.focused) root.current?.querySelector<HTMLInputElement>(SEARCH)?.focus();
  }, [early, type]);

  return (
    <div ref={root} className="contents">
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
    </div>
  );
}
