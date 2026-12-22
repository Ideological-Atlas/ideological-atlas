'use client';

import { useState } from 'react';
import { useFormatter, useTranslations } from 'next-intl';
import { niceMax, type DailyCount } from '@/lib/admin/stats';

/** One column per day. The same numbers are in the table below, and the arrow keys walk the days. */
export function DailyChart({ series, label }: { series: DailyCount[]; label: string }) {
  const t = useTranslations('Admin');
  const format = useFormatter();
  const [active, setActive] = useState<number>();
  const max = niceMax(Math.max(...series.map(day => day.count)));
  const date = (value: string) =>
    format.dateTime(new Date(`${value}T12:00:00Z`), { day: 'numeric', month: 'short', timeZone: 'UTC' });
  const selected = active === undefined ? undefined : series[active];

  const onKeyDown = (event: React.KeyboardEvent) => {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (!step) return;
    event.preventDefault();
    setActive(current => Math.min(series.length - 1, Math.max(0, (current ?? series.length) + step)));
  };

  return (
    <div className="space-y-4">
      <div className="flex gap-3">
        <div
          aria-hidden="true"
          className="text-muted-foreground flex h-44 flex-col justify-between text-right text-xs tabular-nums"
        >
          {[max, max / 2, 0].map(tick => (
            <span key={tick} className="-my-2 leading-4">
              {format.number(tick)}
            </span>
          ))}
        </div>
        <div className="min-w-0 flex-1">
          <div
            role="group"
            tabIndex={0}
            aria-label={t('chart_label', { label })}
            onKeyDown={onKeyDown}
            onFocus={() => setActive(current => current ?? series.length - 1)}
            onBlur={() => setActive(undefined)}
            onPointerLeave={() => setActive(undefined)}
            className="focus-visible:ring-primary relative h-44 rounded-sm outline-none focus-visible:ring-2 focus-visible:ring-offset-4"
          >
            {[0, 50, 100].map(position => (
              <div
                key={position}
                className="border-border absolute inset-x-0 border-t"
                style={{ top: `${position}%` }}
              />
            ))}
            <div className="absolute inset-0 flex">
              {series.map((day, index) => (
                <div
                  key={day.date}
                  onPointerEnter={() => setActive(index)}
                  className="flex h-full min-w-0 flex-1 items-end justify-center px-px"
                >
                  <div
                    className={`bg-primary w-full max-w-6 rounded-t-[4px] transition-opacity ${active === undefined || active === index ? '' : 'opacity-50'}`}
                    style={{ height: `${(day.count / max) * 100}%` }}
                  />
                </div>
              ))}
            </div>
            {selected && active !== undefined && (
              <div
                role="status"
                className="bg-card border-border pointer-events-none absolute top-0 z-10 rounded-md border px-3 py-2 text-sm whitespace-nowrap shadow-md"
                style={
                  active < series.length / 2
                    ? { left: `${((active + 1) / series.length) * 100}%` }
                    : { right: `${(1 - active / series.length) * 100}%` }
                }
              >
                <span className="font-bold">{format.number(selected.count)}</span>{' '}
                <span className="text-muted-foreground">{date(selected.date)}</span>
              </div>
            )}
          </div>
          <div aria-hidden="true" className="text-muted-foreground mt-2 flex justify-between text-xs">
            {[0, Math.floor((series.length - 1) / 2), series.length - 1].map(index => (
              <span key={index}>{date(series[index].date)}</span>
            ))}
          </div>
        </div>
      </div>
      <details className="text-sm">
        <summary className="text-muted-foreground cursor-pointer">{t('chart_table')}</summary>
        <div className="mt-3 max-h-64 overflow-y-auto">
          <table className="w-full max-w-sm text-left tabular-nums">
            <thead>
              <tr className="text-muted-foreground">
                <th scope="col" className="py-1 font-semibold">
                  {t('day')}
                </th>
                <th scope="col" className="py-1 text-right font-semibold">
                  {label}
                </th>
              </tr>
            </thead>
            <tbody>
              {series.toReversed().map(day => (
                <tr key={day.date} className="border-border border-t">
                  <td className="py-1">{date(day.date)}</td>
                  <td className="py-1 text-right">{format.number(day.count)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  );
}
