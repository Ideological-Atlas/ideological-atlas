'use client';

import { useMemo, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { useRouter } from 'next/navigation';
import { AtlasTemplate } from '@/components/templates/AtlasTemplate';
import { AnswersSyncNotice } from '@/components/molecules/AnswersSyncNotice';
import { TrackView } from '@/components/atoms/TrackView';
import { PageHeader } from '@/components/molecules/PageHeader';
import { SectionNavigation } from '@/components/molecules/SectionNavigation';
import { SectionTabs } from '@/components/organisms/Atlas/SectionTabs';
import { LoadError } from '@/components/molecules/LoadError';
import { AtlasSkeleton } from '@/components/molecules/AtlasSkeleton';
import { useProfileComparisonController } from '@/hooks/controllers/useProfileComparisonController';
import { Link } from '@/components/atoms/SmartLink';
import { Sources } from './EntityArticle';
import { ComparisonAxis } from './ComparisonAxis';
import { ProfileComparisonSidebar } from './ProfileComparisonSidebar';
import { useComparisonContext } from '@/hooks/controllers/useComparisonContext';
import { useSectionJustifications } from '@/hooks/controllers/useSectionJustifications';
import { ConditionerList } from '@/components/organisms/Atlas/ConditionerList';
import { minimumCoverage } from '@/lib/coverage';
import { ideaAffinity } from '@/lib/idea-affinity';
import type { IdeologyConditioner } from '@/lib/client/models/IdeologyConditioner';

export function ProfileComparison({ uuid, level }: { uuid: string; level?: string }) {
  const locale = useLocale();
  const t = useTranslations('Connected');
  const atlas = useTranslations('Atlas');
  const router = useRouter();
  const controller = useProfileComparisonController(uuid, level);
  const context = useComparisonContext(controller.data?.complexity_uuid);
  const [selection, setSelection] = useState<{ level: string; section: string }>();
  const [order, setOrder] = useState<'questionnaire' | 'matches' | 'differences'>('questionnaire');
  const [onlyComparable, setOnlyComparable] = useState(false);
  const data = controller.data;
  const sections = useMemo(() => {
    type Section = {
      uuid: string;
      name: string;
      description?: string;
      condition_rules: never[];
    };
    const list: Section[] = [
      ...new Map(
        (data?.comparison_rows ?? []).map(row => [
          row.section_uuid,
          {
            uuid: row.section_uuid,
            name: row.section_name,
            description: row.section_description,
            condition_rules: [] as never[],
          },
        ]),
      ).values(),
    ];
    if (data?.context_rows?.length)
      list.unshift({
        uuid: 'context',
        name: atlas('context_section'),
        description: '',
        condition_rules: [] as never[],
      });
    return list;
  }, [data?.comparison_rows, data?.context_rows, atlas]);
  const selectedSection: string | undefined =
    selection?.level === data?.complexity_uuid &&
    sections.some((section: { uuid: string }) => section.uuid === selection?.section)
      ? selection?.section
      : sections[0]?.uuid;
  const { data: justifications, loading: justificationsLoading } = useSectionJustifications(
    uuid,
    selectedSection === 'context' ? undefined : selectedSection,
  );
  if (!data) return controller.error ? <LoadError onRetry={controller.retry} /> : <AtlasSkeleton />;
  const { profile, entity, sources, comparison, levels, complexity_uuid, comparison_rows, context_rows } = data;
  const contextConditioners = context_rows.map(row => row.conditioner as IdeologyConditioner);
  const contextTargetAnswers = Object.fromEntries(context_rows.map(row => [row.conditioner.uuid, row.target_answer]));
  const contextJustifications = Object.fromEntries(
    context_rows
      .filter(row => row.target_justification)
      .map(row => [row.conditioner.uuid, row.target_justification as string]),
  );
  const contextSourceIds = Object.fromEntries(
    context_rows.map(row => [row.conditioner.uuid, row.target_source_ids ?? []]),
  );
  const contextDependencyNames = {
    ...context.dependencyNames,
    ...Object.fromEntries(context_rows.map(row => [row.conditioner.uuid, row.conditioner.name])),
  };
  const selectSection = (section: string) => setSelection({ level: complexity_uuid ?? '', section });
  const selectLevel = (id: string) => router.push(`/${locale}/profiles/${uuid}?level=${id}`, { scroll: false });
  const sectionIndex = sections.findIndex(section => section.uuid === selectedSection);
  const levelIndex = levels.findIndex(item => item.uuid === complexity_uuid);
  const activeLevel = levels[levelIndex];
  const rows = comparison_rows.filter(
    row => row.section_uuid === selectedSection && (!onlyComparable || row.affinity != null),
  );
  if (order !== 'questionnaire')
    rows.sort((a, b) => {
      if (a.affinity == null) return b.affinity == null ? 0 : 1;
      if (b.affinity == null) return -1;
      return order === 'matches' ? b.affinity - a.affinity : a.affinity - b.affinity;
    });
  const progress = Object.fromEntries(
    sections.map(section => {
      if (section.uuid === 'context') {
        const answered = context_rows.filter(row => row.my_answer != null);
        return [section.uuid, context_rows.length ? Math.round((answered.length * 100) / context_rows.length) : 0];
      }
      const active = comparison_rows.filter(row => row.section_uuid === section.uuid && row.reason !== 'inactive');
      const answered = active.filter(row => row.my_answer?.value != null || row.my_answer?.is_indifferent);
      return [section.uuid, active.length ? Math.round((answered.length * 100) / active.length) : 0];
    }),
  );
  const sectionAffinity = Object.fromEntries(
    sections.map(section => {
      const items = comparison_rows.filter(row => row.section_uuid === section.uuid);
      const answered = items.filter(
        row => row.my_answer?.value != null && !['inactive', 'outside_scope'].includes(row.reason ?? ''),
      );
      const compared = items.filter(row => row.affinity != null);
      const eligible =
        compared.length >= Math.min(3, items.length) &&
        answered.length > 0 &&
        compared.length / answered.length >= minimumCoverage(activeLevel?.complexity, entity.entity_type);
      return [section.uuid, eligible ? ideaAffinity(compared) : null];
    }),
  );
  const nextLevel = sectionIndex === sections.length - 1 && levelIndex < levels.length - 1;
  const move = (direction: number) => {
    const next = sectionIndex + direction;
    if (next >= 0 && next < sections.length) selectSection(sections[next].uuid);
    else if (levels[levelIndex + direction]) selectLevel(levels[levelIndex + direction].uuid);
  };
  return (
    <AtlasTemplate sidebar={<ProfileComparisonSidebar data={data} selectLevel={selectLevel} />}>
      <div data-testid="comparison-workspace" className="flex min-w-0 flex-col gap-6">
        <TrackView name="comparison_viewed" />
        <AnswersSyncNotice />
        <PageHeader
          title={activeLevel?.name ?? t('comparison')}
          description={
            activeLevel?.description || (locale === 'es' ? profile.interpretation_es : profile.interpretation_en)
          }
          affinity={comparison?.affinity}
          variant="other"
        />
        {controller.error && <LoadError onRetry={controller.retry} />}
        {(controller.saveError || context.error) && (
          <p role="alert" className="text-destructive text-sm">
            {t('save_failed')}
          </p>
        )}
        {context.structureError && <LoadError onRetry={context.retry} />}
        <div
          className="text-muted-foreground flex flex-wrap items-center justify-between gap-2 text-xs"
          aria-live="polite"
        >
          {comparison && (
            <span>
              {t('coverage', {
                count: comparison.comparable_axes,
                total: comparison.user_axes,
                coverage: Math.round(comparison.coverage * 100),
              })}
            </span>
          )}
          <Link href={`/${locale}/atlas`} className="text-primary underline">
            {t('edit_answers')}
          </Link>
        </div>
        {comparison?.affinity == null && (
          <p className="text-muted-foreground text-sm">{t(`state_${comparison?.reason ?? 'insufficient_answers'}`)}</p>
        )}
        <section aria-label={t('axis_comparison')} className="space-y-6">
          <h2 className="sr-only">{t('axis_comparison')}</h2>
          <SectionTabs
            sections={sections}
            selectedId={selectedSection ?? null}
            onSelect={selectSection}
            isLoading={false}
            sectionProgressMap={progress}
            affinityMap={sectionAffinity}
            variant="other"
          />
          {selectedSection === 'context' ? (
            <ConditionerList
              conditioners={contextConditioners}
              answers={context.answers}
              otherAnswers={contextTargetAnswers}
              otherJustifications={contextJustifications}
              otherSourceIds={contextSourceIds}
              otherSources={sources}
              onSaveAnswer={context.save}
              onResetAnswer={context.remove}
              isLoading={false}
              dependencyNameMap={contextDependencyNames}
              readOnly={context.saving}
              variant="other"
              targetUsername={entity.name}
            />
          ) : (
            rows.map(row => (
              <ComparisonAxis
                key={row.axis_uuid}
                row={row}
                sources={sources}
                justification={justifications?.items?.[row.axis_uuid]}
                justificationSources={justifications?.sources}
                justificationLoading={justificationsLoading}
                name={entity.name}
                color={entity.color ?? 'var(--other-user)'}
                saving={controller.saving || controller.refreshing}
                onSave={controller.saveAnswer}
                onDelete={controller.deleteAnswer}
              />
            ))
          )}
          {!rows.length && selectedSection !== 'context' && (
            <p className="text-muted-foreground text-sm">{t('no_comparable_axes')}</p>
          )}
        </section>
        <SectionNavigation
          onNext={() => move(1)}
          onPrevious={() => move(-1)}
          onStepClick={index => selectSection(sections[index].uuid)}
          showNext={sectionIndex < sections.length - 1 || levelIndex < levels.length - 1}
          showPrevious={sectionIndex > 0 || levelIndex > 0}
          isNextLevel={nextLevel}
          currentIndex={sectionIndex}
          totalSteps={sections.length}
          completedSteps={sections.map(section => progress[section.uuid] === 100)}
        />
        <details className="text-muted-foreground border-border border-t pt-4 text-sm">
          <summary className="cursor-pointer">{t('comparison_options')}</summary>
          <div className="mt-4 space-y-4">
            <p>{t('axis_comparison_help')}</p>
            <label className="flex flex-wrap items-center gap-3">
              {t('order')}
              <select
                className="bg-background rounded-md border p-2"
                value={order}
                onChange={event => setOrder(event.target.value as typeof order)}
              >
                <option value="questionnaire">{t('questionnaire_order')}</option>
                <option value="matches">{t('matches')}</option>
                <option value="differences">{t('differences')}</option>
              </select>
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={onlyComparable}
                onChange={event => setOnlyComparable(event.target.checked)}
              />
              {t('only_comparable')}
            </label>
            <p>{locale === 'es' ? profile.interpretation_es : profile.interpretation_en}</p>
          </div>
        </details>
        <Sources sources={sources} />
      </div>
    </AtlasTemplate>
  );
}
