'use client';

import { useEffect, useRef, useState } from 'react';
import { AtlasMedia } from '@/components/molecules/AtlasMedia';
import { useLocale, useTranslations } from 'next-intl';
import { ConnectedService } from '@/lib/client/services/ConnectedService';
import type { EntityPage } from '@/lib/client/models/EntityPage';
import { DISCOVERY_CATEGORIES } from '@/hooks/controllers/useDiscoveryController';
import { EntityContent } from './EntityContent';
import { LoadError } from '@/components/molecules/LoadError';
import { EntityCardActions } from './EntityCardActions';

export function QuickView({ uuid, close }: { uuid: string; close: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const t = useTranslations('Connected');
  useEffect(() => {
    dialog.current?.showModal();
  }, []);
  return (
    <dialog
      ref={dialog}
      onClose={close}
      aria-label={t('quick_view')}
      onClick={e => {
        if (e.target === e.currentTarget) close();
      }}
      className="bg-background text-foreground border-border fixed inset-y-0 right-0 left-auto m-0 h-dvh max-h-dvh w-full max-w-xl border-l p-0 shadow-xl backdrop:bg-black/60"
    >
      <div className="bg-background sticky top-0 z-10 flex justify-end border-b px-5 py-3">
        <button
          autoFocus
          onClick={close}
          aria-label={t('close')}
          className="hover:bg-muted focus-visible:ring-ring inline-flex min-h-11 items-center gap-2 rounded-lg px-3 py-2 text-sm font-semibold transition-colors focus-visible:ring-2 focus-visible:outline-none"
        >
          {t('close')}
          <span aria-hidden="true" className="material-symbols-outlined text-lg">
            close
          </span>
        </button>
      </div>
      <div className="p-5 sm:p-8">
        <EntityContent uuid={uuid} quick />
      </div>
    </dialog>
  );
}

export function ConnectedEncyclopedia() {
  const locale = useLocale();
  const t = useTranslations('Connected');
  const [search, setSearch] = useState('');
  const [filters, setFilters] = useState({
    entityType: '',
    tradition: '',
    topic: '',
    place: '',
    periodStart: '',
    periodEnd: '',
  });
  const [offset, setOffset] = useState(0);
  const [facets, setFacets] = useState<Record<string, string[]>>({});
  const [facetLabels, setFacetLabels] = useState<Record<string, string>>({});
  const [selected, setSelected] = useState<string>();
  const [attempt, setAttempt] = useState(0);
  const key = JSON.stringify([search, filters, offset, locale, attempt]);
  const [result, setResult] = useState<{ key: string; data?: EntityPage; error?: boolean }>();
  useEffect(() => {
    let active = true;
    const labels = ConnectedService.entityFacetLabels();
    labels
      .then(data => {
        if (active) setFacetLabels(data);
      })
      .catch(() => {});
    const request = ConnectedService.entityFacets();
    request
      .then(data => {
        if (active) setFacets(data);
      })
      .catch(() => {});
    return () => {
      active = false;
      request.cancel();
      labels.cancel();
    };
  }, [locale]);
  useEffect(() => {
    let active = true;
    const timer = setTimeout(() => {
      ConnectedService.entitiesList({
        search,
        offset,
        limit: 24,
        entityType: filters.entityType || undefined,
        tradition: filters.tradition || undefined,
        topic: filters.topic || undefined,
        place: filters.place || undefined,
        periodStart: filters.periodStart ? Number(filters.periodStart) : undefined,
        periodEnd: filters.periodEnd ? Number(filters.periodEnd) : undefined,
      })
        .then(data => {
          if (active) setResult({ key, data });
        })
        .catch(() => {
          if (active) setResult({ key, error: true });
        });
    }, 180);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [key, filters, search, offset]);
  const current = result?.key === key ? result : undefined;
  const updateFilter = (name: keyof typeof filters, value: string) => {
    setFilters(f => ({ ...f, [name]: value }));
    setOffset(0);
  };
  return (
    <main className="mx-auto max-w-7xl space-y-8 px-4 py-10 sm:px-8">
      {selected && <QuickView uuid={selected} close={() => setSelected(undefined)} />}
      <header className="max-w-3xl space-y-3">
        <h1 className="text-4xl font-black">{t('encyclopedia')}</h1>
        <p className="text-muted-foreground leading-relaxed">{t('encyclopedia_intro')}</p>
      </header>
      <section aria-label={t('filters')} className="bg-card border-border space-y-5 rounded-xl border p-5">
        <label className="block text-sm font-medium">
          {t('search')}
          <input
            type="search"
            value={search}
            onChange={event => {
              setSearch(event.target.value);
              setOffset(0);
            }}
            placeholder={t('search_placeholder')}
            className="bg-background border-border mt-2 w-full rounded-lg border px-4 py-3"
          />
        </label>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <label className="min-w-0 text-sm">
            {t('type')}
            <select
              aria-label={t('type')}
              value={filters.entityType}
              onChange={e => updateFilter('entityType', e.target.value)}
              className="bg-background mt-2 w-full rounded-md border p-2"
            >
              <option value="">{t('all')}</option>
              {DISCOVERY_CATEGORIES.map(c => (
                <option key={c} value={c}>
                  {t(`category_${c}`)}
                </option>
              ))}
            </select>
          </label>
          {(
            [
              ['tradition', 'traditions'],
              ['topic', 'topics'],
              ['place', 'places'],
            ] as const
          ).map(([name, field]) => (
            <label key={name} className="min-w-0 text-sm">
              {t(name)}
              <select
                aria-label={t(name)}
                className="bg-background mt-2 w-full rounded-md border p-2"
                value={filters[name]}
                onChange={e => updateFilter(name, e.target.value)}
              >
                <option value="">{t('all')}</option>
                {(facets[field] ?? []).map(value => (
                  <option key={value} value={value}>
                    {facetLabels[value] ?? value}
                  </option>
                ))}
              </select>
            </label>
          ))}
        </div>
        <div className="flex flex-wrap items-end gap-4">
          {(['periodStart', 'periodEnd'] as const).map(name => (
            <label key={name} className="min-w-0 flex-1 text-sm sm:flex-none">
              {t(name)}
              <input
                type="number"
                className="bg-background mt-2 block w-full rounded-md border p-2 sm:w-36"
                value={filters[name]}
                onChange={e => updateFilter(name, e.target.value)}
              />
            </label>
          ))}
          <button
            onClick={() => {
              setFilters({ entityType: '', tradition: '', topic: '', place: '', periodStart: '', periodEnd: '' });
              setSearch('');
              setOffset(0);
            }}
            className="text-primary rounded-md px-3 py-2 text-sm hover:underline"
          >
            {t('clear_filters')}
          </button>
        </div>
      </section>
      {current?.error ? (
        <LoadError onRetry={() => setAttempt(a => a + 1)} />
      ) : !current?.data ? (
        <p role="status">{t('loading')}</p>
      ) : (
        <>
          <p aria-live="polite" className="text-muted-foreground text-sm">
            {t('entity_count', { count: current.data.count })}
          </p>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {current.data.results.map(entity => (
              <article
                key={entity.uuid}
                role="button"
                tabIndex={0}
                aria-labelledby={`entity-quick-view-label-${entity.uuid}`}
                onClick={() => setSelected(entity.uuid)}
                onKeyDown={event => {
                  if (event.key !== 'Enter' && event.key !== ' ') return;
                  event.preventDefault();
                  setSelected(entity.uuid);
                }}
                className="border-border bg-card hover:border-primary/60 focus-visible:ring-ring group flex min-w-0 cursor-pointer flex-col rounded-xl border shadow-sm transition-all hover:-translate-y-0.5 hover:shadow-lg focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:outline-none"
              >
                <span id={`entity-quick-view-label-${entity.uuid}`} className="sr-only">
                  {t('quick_view')}: {entity.name}
                </span>
                <div className="bg-muted relative flex h-40 items-center justify-center overflow-hidden rounded-t-xl">
                  <AtlasMedia entity={entity} />
                  <span className="bg-background/85 text-foreground absolute right-3 bottom-3 rounded-full px-3 py-1 text-xs font-bold opacity-0 shadow-sm backdrop-blur transition-opacity group-focus-within:opacity-100 group-hover:opacity-100">
                    {t('quick_view')}
                  </span>
                </div>
                <div className="flex flex-1 flex-col gap-3 p-4">
                  <p className="text-primary text-xs font-semibold">{t(`category_${entity.entity_type}`)}</p>
                  <h2 className="group-hover:text-primary text-lg font-bold break-words transition-colors">
                    {entity.name}
                  </h2>
                  <p className="text-muted-foreground line-clamp-3 text-sm leading-relaxed">{entity.description}</p>
                </div>
                <EntityCardActions entityUuid={entity.uuid} publishedProfileUuids={entity.published_profile_uuids} />
              </article>
            ))}
          </div>
          {current.data.count === 0 && <p className="text-muted-foreground py-8">{t('no_results')}</p>}
          <nav aria-label={t('pages')} className="flex items-center justify-between gap-4 border-t pt-5">
            <button
              disabled={!offset}
              onClick={() => setOffset(n => Math.max(0, n - 24))}
              className="rounded-md border px-4 py-2 disabled:opacity-40"
            >
              {t('previous')}
            </button>
            <span className="text-sm">
              {Math.floor(offset / 24) + 1} / {Math.max(1, Math.ceil(current.data.count / 24))}
            </span>
            <button
              disabled={offset + 24 >= current.data.count}
              onClick={() => setOffset(n => n + 24)}
              className="rounded-md border px-4 py-2 disabled:opacity-40"
            >
              {t('next')}
            </button>
          </nav>
        </>
      )}
    </main>
  );
}
