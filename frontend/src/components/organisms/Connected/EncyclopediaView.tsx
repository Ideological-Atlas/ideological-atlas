import type { Ref } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { Link } from '@/components/atoms/SmartLink';
import { button } from '@/components/atoms/button-variants';
import { LoadError } from '@/components/molecules/LoadError';
import { CATALOGUE_PAGE_SIZE, type CatalogueFilter, type CatalogueQuery } from '@/lib/catalogue-query';
import type { EntityPage } from '@/lib/client/models/EntityPage';
import { EncyclopediaCard } from './EncyclopediaCard';
import { EncyclopediaFilters, type Facets } from './EncyclopediaFilters';

/** Cards that can be on screen before anyone scrolls. */
const PRIORITY_CARDS = 2;

interface EncyclopediaViewProps {
  query: CatalogueQuery;
  draft: string;
  facets: Facets;
  data?: EntityPage;
  loading: boolean;
  failed: boolean;
  resultsRef?: Ref<HTMLDivElement>;
  onType: (text: string) => void;
  onFilter: (filter: CatalogueFilter, value: string) => void;
  onClear: () => void;
  onPage: (page: number) => void;
  onOpen: (uuid: string) => void;
  onRetry: () => void;
}

export function EncyclopediaView({
  query,
  draft,
  facets,
  data,
  loading,
  failed,
  resultsRef,
  onType,
  onFilter,
  onClear,
  onPage,
  onOpen,
  onRetry,
}: EncyclopediaViewProps) {
  const locale = useLocale();
  const t = useTranslations('Connected');
  const tCatalogue = useTranslations('Catalogue');
  const pages = Math.max(1, Math.ceil((data?.count ?? 0) / CATALOGUE_PAGE_SIZE));
  const pagerClass = button({ variant: 'outline', className: 'h-11' });
  return (
    <div className="mx-auto w-full max-w-7xl space-y-6 px-4 py-8 sm:space-y-8 sm:px-8 sm:py-10">
      <header className="max-w-3xl space-y-3">
        <h1 className="text-4xl font-black">{t('encyclopedia')}</h1>
        <p className="text-muted-foreground leading-relaxed">{t('encyclopedia_intro')}</p>
      </header>
      <EncyclopediaFilters
        query={query}
        draft={draft}
        facets={facets}
        onType={onType}
        onFilter={onFilter}
        onClear={onClear}
      />
      <div ref={resultsRef} tabIndex={-1} className="scroll-mt-24 space-y-6 outline-none">
        {failed ? (
          <LoadError onRetry={onRetry} />
        ) : (
          <>
            <div className="flex min-h-11 flex-wrap items-center justify-between gap-x-6">
              <p role="status" className="text-muted-foreground text-sm">
                {data && !loading ? t('entity_count', { count: data.count }) : t('loading')}
              </p>
              <Link
                href={`/${locale}/encyclopedia/index`}
                className="text-primary inline-flex min-h-11 items-center text-sm font-semibold underline-offset-4 hover:underline"
              >
                {tCatalogue('index_link')}
              </Link>
            </div>
            <div
              aria-busy={loading}
              className={`grid gap-5 transition-opacity sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 ${loading && data ? 'opacity-50' : ''}`}
            >
              {data
                ? data.results.map((entity, index) => (
                    <EncyclopediaCard
                      key={entity.uuid}
                      entity={entity}
                      onOpen={onOpen}
                      priority={index < PRIORITY_CARDS}
                    />
                  ))
                : Array.from({ length: 8 }, (_, index) => (
                    <div key={index} className="bg-muted h-[23rem] animate-pulse rounded-xl" />
                  ))}
            </div>
            {data?.count === 0 && !loading && <p className="text-muted-foreground py-8">{t('no_results')}</p>}
            {data && data.count > 0 && (
              <nav
                aria-label={t('pages')}
                className="border-border flex items-center justify-between gap-4 border-t pt-5"
              >
                <button
                  type="button"
                  disabled={query.page <= 1}
                  onClick={() => onPage(query.page - 1)}
                  className={pagerClass}
                >
                  {t('previous')}
                </button>
                <span className="text-center text-sm">{tCatalogue('page_of', { page: query.page, total: pages })}</span>
                <button
                  type="button"
                  disabled={query.page >= pages}
                  onClick={() => onPage(query.page + 1)}
                  className={pagerClass}
                >
                  {t('next')}
                </button>
              </nav>
            )}
          </>
        )}
      </div>
    </div>
  );
}
