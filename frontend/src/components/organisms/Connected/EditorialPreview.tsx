'use client';

import { useLocale, useTranslations } from 'next-intl';
import { AtlasMedia } from '@/components/molecules/AtlasMedia';
import { useAdminLabels } from '@/components/organisms/admin/shared';
import { env } from '@/env';
import type { AdminRow } from '@/lib/admin/client';
import type { Position } from '@/lib/client/models/Position';
import { formatPeriod } from '@/lib/period';

type Media = Record<string, string | null>;

const mediaUrl = (path?: string | null) =>
  !path || /^https?:/.test(path) ? (path ?? null) : `${env.NEXT_PUBLIC_MEDIA_BASE_URL}/${path.replace(/^\//, '')}`;

/** How a record reads for a visitor, in both languages, before saving it. */
export function EditorialPreview({ record, title }: { record: AdminRow; title: string }) {
  const t = useTranslations('Connected');
  const tAdmin = useTranslations('Admin');
  const locale = useLocale();
  const labels = useAdminLabels();
  const media = record.media as Media | null | undefined;
  const positions = record.positions as Position[] | undefined;
  const text = (language: string) =>
    ['description', 'interpretation', 'note'].map(name => record[`${name}_${language}`]).find(Boolean);

  return (
    <article className="border-border overflow-hidden rounded-xl border">
      {'entity_type' in record && (
        <div className="relative h-56">
          <AtlasMedia
            entity={
              {
                name: title,
                entity_type: record.entity_type,
                color: record.color ?? null,
                image_url: mediaUrl(media?.path),
                image_alt: media?.[`alt_${locale}`] ?? null,
                media: media ?? null,
              } as React.ComponentProps<typeof AtlasMedia>['entity']
            }
          />
        </div>
      )}
      <div className="space-y-5 p-5">
        <header className="space-y-1">
          <p className="text-primary text-xs font-semibold">
            {[
              typeof record.entity_type === 'string' && t(`category_${record.entity_type}`),
              typeof record.status === 'string' && labels.option(record.status),
            ]
              .filter(Boolean)
              .join(' · ')}
          </p>
          {'name_es' in record ? (
            <>
              <h3 className="text-2xl font-bold">{String(record.name_es || tAdmin('empty_value'))}</h3>
              <p className="text-muted-foreground text-lg">{String(record.name_en || tAdmin('empty_value'))}</p>
            </>
          ) : (
            <h3 className="text-xl font-bold">{title}</h3>
          )}
          {(record.period_start != null || record.period_end != null) && (
            <p className="text-muted-foreground text-sm">
              {formatPeriod(record.period_start as number | null, record.period_end as number | null)}
            </p>
          )}
          {typeof record.url === 'string' && <p className="text-muted-foreground text-sm break-all">{record.url}</p>}
        </header>
        {!('url' in record) && (
          <div className="grid gap-5 sm:grid-cols-2">
            {['es', 'en'].map(language => (
              <div key={language}>
                <h4 className="text-muted-foreground text-xs font-semibold">{language.toUpperCase()}</h4>
                <p className="mt-1 text-sm leading-relaxed whitespace-pre-line">
                  {String(text(language) ?? tAdmin('empty_value'))}
                </p>
              </div>
            ))}
          </div>
        )}
        {positions && (
          <p className="text-sm">
            {tAdmin('preview_positions', {
              total: positions.length,
              numeric: positions.filter(position => position.status === 'numeric').length,
              unsourced: positions.filter(position => position.status === 'numeric' && !position.source_ids?.length)
                .length,
            })}
          </p>
        )}
      </div>
    </article>
  );
}
