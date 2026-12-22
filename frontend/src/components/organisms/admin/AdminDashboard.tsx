'use client';

import Link from 'next/link';
import { useCallback, useEffect, useState } from 'react';
import { useFormatter, useLocale, useTranslations } from 'next-intl';

import { ADMIN_CONTENT } from '@/lib/admin/config';
import { adminRequest } from '@/lib/admin/client';
import { fillDays, FUNNEL, OTHER_EVENTS, total, type AdminStats, type DailyCount } from '@/lib/admin/stats';
import { cn } from '@/lib/utils';
import { DailyChart } from './DailyChart';
import { inputClass, PanelError, PanelHeader, useAdminErrorText } from './shared';

const RANGES = [7, 30, 90];
const card = 'bg-card border-border rounded-xl border p-5';

function EventBars({ names, events }: { names: readonly string[]; events: Record<string, DailyCount[]> }) {
  const t = useTranslations('Admin');
  const format = useFormatter();
  const rows = names.map(name => ({ name, count: total(events[name]) }));
  const max = Math.max(1, ...rows.map(row => row.count));
  return (
    <ul className="space-y-3 text-sm">
      {rows.map(({ name, count }) => (
        <li key={name} className="grid grid-cols-[minmax(0,11rem)_minmax(0,1fr)] items-center gap-3">
          <span>{t(`events.${name}`)}</span>
          <span className="flex items-center gap-2">
            <span
              className="bg-primary h-4 rounded-r-[4px]"
              style={{ width: `${(count / max) * 80}%`, minWidth: count ? 2 : 0 }}
            />
            <span className="font-semibold tabular-nums">{format.number(count)}</span>
          </span>
        </li>
      ))}
    </ul>
  );
}

export function AdminDashboard() {
  const t = useTranslations('Admin');
  const format = useFormatter();
  const locale = useLocale();
  const errorText = useAdminErrorText();
  const [days, setDays] = useState(30);
  const [version, setVersion] = useState(0);
  const [loaded, setLoaded] = useState<{ days: number; stats: AdminStats }>();
  const [failure, setFailure] = useState<unknown>();
  const [metric, setMetric] = useState('signups');

  useEffect(() => {
    let active = true;
    adminRequest<AdminStats>(`stats/?days=${days}`)
      .then(stats => {
        if (!active) return;
        setLoaded({ days, stats });
        setFailure(undefined);
      })
      .catch(caught => {
        if (active) setFailure(caught);
      });
    return () => {
      active = false;
    };
  }, [days, version]);

  const retry = useCallback(() => setVersion(current => current + 1), []);
  const stats = loaded?.stats;
  const refreshing = !!loaded && loaded.days !== days && !failure;
  const metricLabel = metric === 'signups' ? t('signups') : t(`events.${metric}`);

  return (
    <div className="space-y-10">
      <section className="space-y-6">
        <PanelHeader title={t('title')} description={t('summary_help')}>
          <select
            className={inputClass}
            aria-label={t('range')}
            value={days}
            onChange={event => setDays(Number(event.target.value))}
          >
            {RANGES.map(value => (
              <option key={value} value={value}>
                {t('last_days', { days: value })}
              </option>
            ))}
          </select>
        </PanelHeader>
        <PanelError onRetry={retry}>{failure ? errorText(failure) : ''}</PanelError>
        {!stats && !failure && <p className="text-muted-foreground text-sm">{t('loading')}</p>}
        {stats && (
          <div className={`space-y-6 transition-opacity ${refreshing ? 'opacity-50' : ''}`} aria-busy={refreshing}>
            <dl className="grid grid-cols-2 gap-4 lg:grid-cols-4">
              {[
                {
                  label: t('tile_users'),
                  value: stats.users.total,
                  note: t('tile_users_note', { count: stats.users.unverified }),
                },
                { label: t('signups'), value: total(stats.signups), note: t('last_days', { days: loaded.days }) },
                { label: t('tile_entities'), value: stats.content.entities, note: t('tile_published') },
                { label: t('tile_profiles'), value: stats.content.profiles, note: t('tile_published') },
              ].map(tile => (
                <div key={tile.label} className={card}>
                  <dt className="text-muted-foreground text-sm">{tile.label}</dt>
                  <dd className="mt-1 text-3xl font-semibold">{format.number(tile.value)}</dd>
                  <dd className="text-muted-foreground mt-1 text-xs">{tile.note}</dd>
                </div>
              ))}
            </dl>
            <div className="grid gap-6 lg:grid-cols-2">
              <section className={`${card} space-y-5`}>
                <div>
                  <h2 className="font-bold">{t('funnel_title')}</h2>
                  <p className="text-muted-foreground text-sm">{t('funnel_help')}</p>
                </div>
                <EventBars names={FUNNEL} events={stats.events} />
              </section>
              <section className={`${card} space-y-5`}>
                <div>
                  <h2 className="font-bold">{t('other_events_title')}</h2>
                  <p className="text-muted-foreground text-sm">{t('other_events_help')}</p>
                </div>
                <EventBars names={OTHER_EVENTS} events={stats.events} />
              </section>
            </div>
            <section className={`${card} space-y-5`}>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="font-bold">{t('daily_title')}</h2>
                <select
                  className={cn(inputClass, 'w-auto')}
                  aria-label={t('daily_metric')}
                  value={metric}
                  onChange={event => setMetric(event.target.value)}
                >
                  <option value="signups">{t('signups')}</option>
                  {[...FUNNEL, ...OTHER_EVENTS].map(name => (
                    <option key={name} value={name}>
                      {t(`events.${name}`)}
                    </option>
                  ))}
                </select>
              </div>
              <DailyChart
                label={metricLabel}
                series={fillDays(metric === 'signups' ? stats.signups : stats.events[metric], loaded.days)}
              />
            </section>
          </div>
        )}
      </section>

      <section className="space-y-4">
        <div>
          <h2 className="text-xl font-bold">{t('content_title')}</h2>
          <p className="text-muted-foreground text-sm">{t('content_help')}</p>
        </div>
        <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {ADMIN_CONTENT.map(key => (
            <li key={key}>
              <Link
                href={`/${locale}/admin/${key}`}
                className={`${card} hover:border-primary flex h-full items-start justify-between gap-3 transition-colors`}
              >
                <span>
                  <span className="block font-semibold">{t(`resources.${key}`)}</span>
                  <span className="text-muted-foreground mt-1 block text-sm">{t(`resources_help.${key}`)}</span>
                </span>
                {typeof stats?.[key] === 'number' && (
                  <span className="text-muted-foreground text-sm font-semibold tabular-nums">
                    {format.number(stats[key])}
                  </span>
                )}
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
