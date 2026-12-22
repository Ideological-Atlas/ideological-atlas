'use client';

import { useTranslations } from 'next-intl';
import type { AdminRow } from '@/lib/admin/form';
import { useAdminLabels } from './shared';

const LONGEST = 600;

function describe(value: unknown): string {
  if (value == null || value === '' || (Array.isArray(value) && !value.length)) return '';
  if (typeof value === 'object') {
    const text =
      Array.isArray(value) && value.every(item => typeof item !== 'object')
        ? value.join('\n')
        : JSON.stringify(value, null, 1);
    return text.length > LONGEST ? `${text.slice(0, LONGEST)}…` : text;
  }
  return String(value);
}

/** What each edited field had and what it is going to have. */
export function ChangeList({
  names,
  before,
  after,
  format,
}: {
  names: string[];
  before: AdminRow;
  after: AdminRow;
  /** Readable text for values that are only identifiers. */
  format?: (name: string, value: unknown) => string | undefined;
}) {
  const t = useTranslations('Admin');
  const labels = useAdminLabels();
  const text = (name: string, value: unknown) => {
    if (typeof value === 'boolean') return t(value ? 'yes' : 'no');
    return format?.(name, value) ?? describe(value);
  };

  if (!names.length) return <p className="text-muted-foreground text-sm">{t('no_changes')}</p>;
  return (
    <dl className="divide-border divide-y text-sm">
      {names.map(name => (
        <div key={name} className="space-y-2 py-3 first:pt-0">
          <dt className="font-semibold">{labels.field(name)}</dt>
          <dd className="grid gap-2 sm:grid-cols-2">
            {[
              {
                label: t('before'),
                value: name in before && before[name] === undefined ? t('unknown') : text(name, before[name]),
              },
              { label: t('after'), value: text(name, after[name]) },
            ].map((side, index) => (
              <div key={side.label} className="bg-secondary/50 min-w-0 rounded-md p-3">
                <p className="text-muted-foreground mb-1 text-xs font-semibold">{side.label}</p>
                <p className={`break-words whitespace-pre-wrap ${index ? '' : 'text-muted-foreground'}`}>
                  {side.value || t('empty_value')}
                </p>
              </div>
            ))}
          </dd>
        </div>
      ))}
    </dl>
  );
}
