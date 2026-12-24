'use client';

import { useLocale, useTranslations } from 'next-intl';
import { AxisCard } from '@/components/molecules/AxisCard';
import { SourceList } from '@/components/molecules/SourceList';
import type { ComparisonRow } from '@/lib/client/models/ComparisonRow';
import type { PositionJustification } from '@/lib/client/models/PositionJustification';
import type { Source } from '@/lib/client/models/Source';
import type { AnswerUpdatePayload } from '@/store/useAtlasStore';

export function ComparisonAxis({
  row,
  sources,
  justification,
  justificationSources,
  justificationLoading = false,
  name,
  color,
  onSave,
  onDelete,
  saving,
}: {
  row: ComparisonRow;
  sources: Source[];
  justification?: PositionJustification;
  justificationSources?: Source[];
  justificationLoading?: boolean;
  name: string;
  color: string;
  onSave: (uuid: string, payload: AnswerUpdatePayload) => void;
  onDelete: (uuid: string) => void;
  saving: boolean;
}) {
  const t = useTranslations('Connected');
  const locale = useLocale();
  const numeric = row.position?.status === 'numeric';
  const mine = row.my_answer;
  const position = row.position;
  const detailed = justification?.es || justification?.en ? justification : undefined;
  const sourceCatalog = justificationSources?.length ? justificationSources : sources;
  const sourceIds = detailed?.source_ids?.length ? detailed.source_ids : (position?.source_ids ?? []);
  const otherNotAnsweredLabel = numeric ? undefined : t(`position_${position?.status ?? 'no_evidence'}`);
  return (
    <section data-testid="comparison-axis">
      <AxisCard
        axis={{
          uuid: row.axis_uuid,
          name: row.name,
          description: row.description,
          left_label: row.left_label,
          right_label: row.right_label,
          midpoints: row.midpoints,
          condition_rules: [],
        }}
        answerData={mine ?? undefined}
        otherAnswerData={
          numeric && position
            ? {
                value: position.value ?? null,
                margin_left: position.margin_left,
                margin_right: position.margin_right,
                is_indifferent: false,
              }
            : undefined
        }
        otherNotAnsweredLabel={otherNotAnsweredLabel}
        affinity={row.affinity ?? undefined}
        targetUsername={name}
        hasTargetUser
        otherCustomColor={color}
        dependencyNames={[]}
        onSave={onSave}
        onDelete={onDelete}
        readOnly={saving || row.reason === 'inactive'}
      >
        {row.reason && !['unanswered'].includes(row.reason) && (
          <p className="text-muted-foreground text-xs">
            {t('excluded_reason', { reason: t(`position_${row.reason}`) })}
          </p>
        )}
        <details className="border-border border-t pt-3 text-sm">
          <summary className="text-muted-foreground cursor-pointer">{t('comparison_details')}</summary>
          <div className="mt-4 space-y-3">
            {row.justification && (
              <div className="space-y-3 leading-relaxed">
                <p className="text-foreground font-semibold">{t('comparison_why')}</p>
                {justificationLoading && !detailed ? (
                  <div className="space-y-2" role="status" aria-label={t('justification_loading')}>
                    <div className="bg-muted h-3 w-full animate-pulse rounded" />
                    <div className="bg-muted h-3 w-11/12 animate-pulse rounded" />
                    <div className="bg-muted h-3 w-9/12 animate-pulse rounded" />
                  </div>
                ) : (
                  (detailed ? localizedJustification(detailed, locale) : row.justification)
                    .split(/\n{1,}/)
                    .map(paragraph => paragraph.trim())
                    .filter(Boolean)
                    .map((paragraph, index) => <p key={index}>{paragraph}</p>)
                )}
              </div>
            )}
            <dl className="grid gap-3 sm:grid-cols-2">
              <div>
                <dt className="text-muted-foreground">{t('my_value')}</dt>
                <dd>
                  {mine?.value != null && !mine.is_indifferent
                    ? `${mine.value} (−${mine.margin_left ?? 0}/+${mine.margin_right ?? 0})`
                    : t(mine?.is_indifferent ? 'position_indifferent' : 'position_unanswered')}
                </dd>
              </div>
              <div>
                <dt className="text-muted-foreground">{t('profile_value')}</dt>
                <dd>
                  {numeric && position
                    ? `${position.value} (−${position.margin_left ?? 0}/+${position.margin_right ?? 0})`
                    : t(`position_${position?.status ?? 'no_evidence'}`)}
                </dd>
              </div>
            </dl>
            {sourceIds.length ? (
              <div className="space-y-2">
                <p className="text-muted-foreground text-xs">{t('comparison_sources')}</p>
                <SourceList ids={sourceIds} sources={sourceCatalog} emptyLabel={t('sources_pending')} />
              </div>
            ) : null}
          </div>
        </details>
      </AxisCard>
    </section>
  );
}

function localizedJustification(item: PositionJustification, locale: string) {
  const preferred = locale === 'en' ? item.en : item.es;
  return preferred || item.es || item.en || '';
}
