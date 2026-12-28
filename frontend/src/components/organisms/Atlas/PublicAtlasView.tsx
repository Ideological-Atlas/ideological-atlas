'use client';

import { useEffect } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { Link } from '@/components/atoms/SmartLink';
import { AnswersSyncNotice } from '@/components/molecules/AnswersSyncNotice';
import { CompareInvite } from '@/components/molecules/CompareInvite';
import { LoadError } from '@/components/molecules/LoadError';
import { StatusMessage } from '@/components/molecules/StatusMessage';
import { trackOnce } from '@/lib/events';
import { useAtlasStore } from '@/store/useAtlasStore';
import { ComplexitySelector } from './ComplexitySelector';
import { SectionTabs } from './SectionTabs';
import { AxisList } from './AxisList';
import { ConditionerList } from './ConditionerList';
import { PageHeader } from '@/components/molecules/PageHeader';
import { ProfileHeader } from '@/components/molecules/ProfileHeader';
import { SectionNavigation } from '@/components/molecules/SectionNavigation';
import { AtlasSkeleton } from '@/components/molecules/AtlasSkeleton';
import { AtlasTemplate } from '@/components/templates/AtlasTemplate';
import { usePublicAtlasController } from '@/hooks/controllers/usePublicAtlasController';
import { useAuthStore } from '@/store/useAuthStore';

interface PublicAtlasViewProps {
  uuid: string;
}

export function PublicAtlasView({ uuid }: PublicAtlasViewProps) {
  const t = useTranslations('Atlas');
  const tShare = useTranslations('Share');
  const tConnected = useTranslations('Connected');
  const locale = useLocale();
  const { state, loading, failure, retry, actions } = usePublicAtlasController(uuid, t('context_section'));
  const { isAuthenticated, user: authUser } = useAuthStore();

  const structureError = useAtlasStore(s => s.structureError);
  const loaded = Boolean(state.answerData);
  useEffect(() => {
    if (loaded) trackOnce('comparison_viewed');
  }, [loaded]);

  if (failure === 'missing')
    return (
      <div className="mx-auto flex max-w-lg flex-col items-center gap-6 px-4 py-16 text-center">
        <StatusMessage icon="link_off" title={tShare('not_found_title')} description={tShare('not_found_help')} />
        <Link
          href={`/${locale}/test`}
          className="bg-primary text-primary-foreground hover:bg-primary-hover rounded-lg px-6 py-3 font-bold"
        >
          {tConnected('quick_test')}
        </Link>
      </div>
    );
  if (failure || structureError)
    return <LoadError onRetry={() => void (structureError ? useAtlasStore.getState().fetchAllData() : retry())} />;

  if (loading.isGlobalLoading) {
    return <AtlasSkeleton />;
  }

  const targetUser = state.answerData?.completed_by;

  const isSelfView =
    isAuthenticated &&
    ((authUser?.uuid && targetUser?.uuid && authUser.uuid === targetUser.uuid) ||
      (authUser?.username && targetUser?.username && authUser.username === targetUser.username));

  const effectiveVariant = isSelfView ? 'default' : 'other';

  const currentLevelAffinity =
    !isSelfView && state.selectedComplexity ? state.complexityAffinityMap[state.selectedComplexity] : undefined;

  const effectiveAffinity = isSelfView ? null : state.affinity;
  const effectiveSectionAffinity = isSelfView ? undefined : state.sectionAffinityMap;
  const effectiveAxisAffinity = isSelfView ? undefined : state.axisAffinityMap;

  const completedSteps = state.displaySections.map(section => (state.sectionProgressMap[section.uuid] || 0) === 100);

  return (
    <>
      {!isSelfView && (
        <div className="mx-auto w-full max-w-[1400px] px-5 pt-6 empty:hidden md:px-10 md:pt-8">
          <CompareInvite uuid={uuid} username={targetUser?.username} />
        </div>
      )}
      <AtlasTemplate
        sidebar={
          <>
            <div className="mb-3 flex flex-col gap-1 px-1 lg:mb-6">
              <h2 className="text-foreground text-base font-bold tracking-tight lg:text-lg">{t('complexity_level')}</h2>
              <p className="text-muted-foreground hidden text-xs lg:block">{t('complexity_subtitle')}</p>
            </div>

            <ComplexitySelector
              complexities={state.complexities}
              selectedId={state.selectedComplexity}
              onSelect={actions.selectComplexity}
              isLoading={false}
              progressMap={state.progressMap}
              myProgressMap={isSelfView ? undefined : state.myProgressMap}
              targetUsername={targetUser?.username}
              viewerUsername={authUser?.username}
              affinityMap={isSelfView ? undefined : state.complexityAffinityMap}
              variant={effectiveVariant}
            />
          </>
        }
      >
        <AnswersSyncNotice />
        <ProfileHeader
          user={targetUser || null}
          affinity={effectiveAffinity}
          isPublic={targetUser?.is_public ?? false}
          createdDate={state.answerData?.created}
        />

        <PageHeader
          title={state.selectedComplexityObj?.name || t('header_title')}
          description={state.selectedComplexityObj?.description || t('header_description')}
          affinity={currentLevelAffinity}
          variant={effectiveVariant}
        />

        <div className="flex flex-col gap-6">
          <SectionTabs
            sections={state.displaySections}
            selectedId={state.selectedSection}
            onSelect={actions.selectSection}
            isLoading={loading.isSectionLoading}
            affinityMap={effectiveSectionAffinity}
            variant={effectiveVariant}
            sectionProgressMap={state.sectionProgressMap}
          />

          {state.isContextSelected ? (
            <ConditionerList
              conditioners={state.currentConditioners}
              answers={isSelfView ? state.theirConditionerAnswers : state.myConditionerAnswers}
              otherAnswers={!isSelfView ? state.theirConditionerAnswers : undefined}
              targetUsername={targetUser?.username}
              onSaveAnswer={actions.saveConditioner}
              onResetAnswer={actions.deleteConditioner}
              isLoading={false}
              dependencyNameMap={state.dependencyNameMap}
              readOnly={false}
              variant={effectiveVariant}
            />
          ) : (
            <AxisList
              axes={state.currentAxes}
              answers={state.theirAxisAnswers}
              myAnswers={!isSelfView ? state.myAxisAnswers : undefined}
              axisAffinityMap={effectiveAxisAffinity}
              targetUsername={targetUser?.username}
              onSaveAnswer={actions.saveAnswer}
              onDeleteAnswer={actions.deleteAnswer}
              isLoading={false}
              isLevelLoading={false}
              readOnly={false}
              variant={effectiveVariant}
            />
          )}

          <SectionNavigation
            onNext={actions.next}
            onPrevious={actions.previous}
            onStepClick={actions.jumpToSection}
            showNext={state.navigation.showNext}
            showPrevious={state.navigation.showPrevious}
            isNextLevel={state.navigation.isNextLevel}
            currentIndex={state.navigation.currentIndex}
            totalSteps={state.navigation.totalSteps}
            completedSteps={completedSteps}
          />
        </div>
      </AtlasTemplate>
    </>
  );
}
