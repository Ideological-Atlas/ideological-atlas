'use client';

import { useId, useState } from 'react';
import { useTranslations } from 'next-intl';
import { DISCOVERY_CATEGORIES } from '@/hooks/controllers/useDiscoveryController';
import { activeFilters, type CatalogueFilter, type CatalogueQuery } from '@/lib/catalogue-query';

const FACETS = [
  ['tradition', 'traditions'],
  ['topic', 'topics'],
  ['place', 'places'],
] as const;
const YEARS = [
  ['from', 'periodStart'],
  ['to', 'periodEnd'],
] as const;
const FIELD_CLASS = 'bg-background border-border mt-2 min-h-11 w-full rounded-lg border px-3';

export interface Facets {
  values: Record<string, string[]>;
  labels: Record<string, string>;
}

export function EncyclopediaFilters({
  query,
  draft,
  facets,
  onType,
  onFilter,
  onClear,
}: {
  query: CatalogueQuery;
  draft: string;
  facets: Facets;
  onType: (text: string) => void;
  onFilter: (filter: CatalogueFilter, value: string) => void;
  onClear: () => void;
}) {
  const t = useTranslations('Connected');
  const tCatalogue = useTranslations('Catalogue');
  const panelId = useId();
  const [expanded, setExpanded] = useState(false);
  const active = activeFilters(query);
  return (
    <section aria-label={t('filters')} className="bg-card border-border rounded-xl border p-4 sm:p-5">
      <label className="block text-sm font-medium">
        {t('search')}
        <input
          type="search"
          value={draft}
          onChange={event => onType(event.target.value)}
          placeholder={t('search_placeholder')}
          className={FIELD_CLASS}
        />
      </label>
      <button
        type="button"
        aria-expanded={expanded}
        aria-controls={panelId}
        onClick={() => setExpanded(value => !value)}
        className="mt-3 flex min-h-11 w-full items-center justify-between gap-2 rounded-lg text-sm font-semibold sm:hidden"
      >
        <span>
          {tCatalogue('filters_toggle')}
          {active > 0 && (
            <span className="text-primary ml-2 font-medium">{tCatalogue('filters_active', { count: active })}</span>
          )}
        </span>
        <span aria-hidden="true" className="material-symbols-outlined">
          {expanded ? 'keyboard_arrow_up' : 'keyboard_arrow_down'}
        </span>
      </button>
      <div id={panelId} className={`mt-4 space-y-4 sm:block ${expanded ? '' : 'hidden'}`}>
        <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
          <label className="min-w-0 text-sm">
            {t('type')}
            <select
              value={query.type}
              onChange={event => onFilter('type', event.target.value)}
              className={FIELD_CLASS}
              aria-label={t('type')}
            >
              <option value="">{t('all')}</option>
              {DISCOVERY_CATEGORIES.map(category => (
                <option key={category} value={category}>
                  {t(`category_${category}`)}
                </option>
              ))}
            </select>
          </label>
          {FACETS.map(([filter, field]) => {
            const options = facets.values[field] ?? [];
            const chosen = query[filter];
            return (
              <label key={filter} className="min-w-0 text-sm">
                {t(filter)}
                <select
                  value={chosen}
                  onChange={event => onFilter(filter, event.target.value)}
                  className={FIELD_CLASS}
                  aria-label={t(filter)}
                >
                  <option value="">{t('all')}</option>
                  {/* A shared link can arrive before the options do. */}
                  {(chosen && !options.includes(chosen) ? [chosen, ...options] : options).map(value => (
                    <option key={value} value={value}>
                      {facets.labels[value] ?? value}
                    </option>
                  ))}
                </select>
              </label>
            );
          })}
        </div>
        <div className="flex flex-wrap items-end gap-4">
          {YEARS.map(([filter, label]) => (
            <YearField
              key={`${filter}-${query[filter]}`}
              label={t(label)}
              value={query[filter]}
              onApply={value => onFilter(filter, value)}
            />
          ))}
          {(active > 0 || query.q) && (
            <button
              type="button"
              onClick={onClear}
              className="text-primary min-h-11 rounded-md px-3 text-sm font-semibold underline-offset-4 hover:underline"
            >
              {t('clear_filters')}
            </button>
          )}
        </div>
      </div>
    </section>
  );
}

/** Applied when it is finished: the first digits of a year are not the year someone wants. */
function YearField({ label, value, onApply }: { label: string; value: string; onApply: (value: string) => void }) {
  const [text, setText] = useState(value);
  const apply = () => {
    if (text !== value) onApply(text);
  };
  return (
    <label className="min-w-0 flex-1 text-sm sm:flex-none">
      {label}
      <input
        type="number"
        inputMode="numeric"
        value={text}
        onChange={event => setText(event.target.value)}
        onBlur={apply}
        onKeyDown={event => event.key === 'Enter' && apply()}
        className={`${FIELD_CLASS} block sm:w-36`}
      />
    </label>
  );
}
