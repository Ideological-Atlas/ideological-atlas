'use client';

import { useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import type { ProfileComparisonResponse } from '@/lib/client/models/ProfileComparisonResponse';
import { AtlasMedia } from '@/components/molecules/AtlasMedia';
import { ComplexitySelector } from '@/components/organisms/Atlas/ComplexitySelector';
import { Button } from '@/components/atoms/Button';
import { Link } from '@/components/atoms/SmartLink';
import { EntityLinks } from './EntityArticle';
import { QuickView } from './EntityQuickView';
import { entityHref } from '@/lib/entity-links';
import { formatPeriod } from '@/lib/period';

export function ProfileComparisonSidebar({
  data,
  selectLevel,
}: {
  data: ProfileComparisonResponse;
  selectLevel: (uuid: string) => void;
}) {
  const t = useTranslations('Connected');
  const encyclopedia = useTranslations('Encyclopedia');
  const atlas = useTranslations('Atlas');
  const locale = useLocale();
  const [open, setOpen] = useState(false);
  const { entity, profile, levels, complexity_uuid } = data;
  const progress = Object.fromEntries(
    levels.map(level => [
      level.uuid,
      level.public_axes ? Math.round((level.profile_axes * 100) / level.public_axes) : 0,
    ]),
  );
  const mine = Object.fromEntries(
    levels.map(level => [
      level.uuid,
      level.active_axes ? Math.round((level.answered_axes * 100) / level.active_axes) : 0,
    ]),
  );
  return (
    <div data-testid="comparison-sidebar" className="flex min-w-0 flex-col gap-6">
      {open && <QuickView uuid={entity.uuid} close={() => setOpen(false)} />}
      <div className="bg-card border-border overflow-hidden rounded-3xl border shadow-xl">
        <div className="relative h-48">
          <AtlasMedia entity={entity} />
        </div>
        <div className="space-y-3 p-4">
          <p className="text-primary text-xs font-semibold">{t(`category_${entity.entity_type}`)}</p>
          <h2 className="text-2xl leading-tight font-black">{entity.name}</h2>
          <div className="bg-secondary/50 border-border/50 rounded-xl border p-3 text-sm">
            <p className="text-muted-foreground text-xs">{t('profile_stage')}</p>
            <p className="font-semibold">{locale === 'es' ? profile.name_es : profile.name_en}</p>
            <p className="text-muted-foreground mt-1">{formatPeriod(profile.period_start, profile.period_end)}</p>
          </div>
          <Button
            onClick={() => setOpen(true)}
            className="bg-accent-strong hover:bg-accent-strong-hover w-full justify-center gap-2 text-xs font-bold text-white"
          >
            {encyclopedia('read_full_article')}
            <span className="material-symbols-outlined text-lg">arrow_forward</span>
          </Button>
        </div>
      </div>
      <nav aria-label={t('level')} className="space-y-3">
        <h2 className="text-muted-foreground text-sm font-bold tracking-widest uppercase">
          {atlas('complexity_level')}
        </h2>
        <ComplexitySelector
          complexities={levels}
          selectedId={complexity_uuid}
          onSelect={selectLevel}
          isLoading={false}
          progressMap={progress}
          myProgressMap={mine}
          targetUsername={entity.name}
          affinityMap={Object.fromEntries(levels.map(level => [level.uuid, level.affinity]))}
          variant="other"
          customHexColor={entity.color}
        />
        <p className="text-muted-foreground text-xs">{t('profile_progress_help')}</p>
      </nav>
      <EntityLinks entity={entity} />
      <Link href={`/${locale}/atlas/discovery`} className="text-muted-foreground hover:text-primary text-sm">
        ← {t('title')}
      </Link>
      <Link href={entityHref(locale, entity)} className="text-primary text-sm underline">
        {t('open_entity')}
      </Link>
    </div>
  );
}
