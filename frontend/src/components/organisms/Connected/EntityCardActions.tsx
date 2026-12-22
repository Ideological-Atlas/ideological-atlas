'use client';

import { useEffect, useRef, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { useRouter } from 'next/navigation';
import { Link } from '@/components/atoms/SmartLink';
import { ConnectedService } from '@/lib/client/services/ConnectedService';
import type { ProfileSummary } from '@/lib/client/models/ProfileSummary';
import { entityHref } from '@/lib/entity-links';
import { formatPeriod } from '@/lib/period';

function profileName(profile: ProfileSummary, locale: string) {
  return locale === 'es' ? profile.name_es : profile.name_en;
}

function profileHref(locale: string, uuid: string) {
  return `/${locale}/profiles/${uuid}`;
}

export function EntityCardActions({
  entity,
  publishedProfileUuids,
}: {
  entity: { uuid: string; slug?: string | null; name: string };
  /** Published stages of the entity, when the catalogue already resolved them. */
  publishedProfileUuids?: string[] | null;
}) {
  const locale = useLocale();
  const entityUuid = entity.uuid;
  const router = useRouter();
  const t = useTranslations('Connected');
  const [profiles, setProfiles] = useState<ProfileSummary[]>();
  const [isLoading, setIsLoading] = useState(false);
  const [isStagePickerOpen, setIsStagePickerOpen] = useState(false);
  const atlasButtonRef = useRef<HTMLButtonElement>(null);
  const unavailableId = `atlas-unavailable-${entityUuid}`;
  const knownUuids = publishedProfileUuids ?? undefined;
  const stageCount = profiles?.length ?? knownUuids?.length;
  const opensStagePicker = stageCount === undefined || stageCount > 1;
  const hasNoStage = stageCount === 0;
  const singleStageHref =
    profiles?.length === 1
      ? profileHref(locale, profiles[0].uuid)
      : knownUuids?.length === 1
        ? profileHref(locale, knownUuids[0])
        : undefined;

  useEffect(() => {
    if (!isStagePickerOpen) return;
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key !== 'Escape') return;
      event.preventDefault();
      event.stopPropagation();
      setIsStagePickerOpen(false);
      atlasButtonRef.current?.focus({ preventScroll: true });
    };
    document.addEventListener('keydown', closeOnEscape);
    return () => document.removeEventListener('keydown', closeOnEscape);
  }, [isStagePickerOpen]);

  const openAtlas = () => {
    if (isLoading || hasNoStage) return;
    if (profiles) {
      if (profiles.length === 1) router.push(profileHref(locale, profiles[0].uuid));
      if (profiles.length > 1) setIsStagePickerOpen(open => !open);
      return;
    }
    setIsLoading(true);
    ConnectedService.profilesList({ entityUuid })
      .then(nextProfiles => {
        setProfiles(nextProfiles);
        if (nextProfiles.length === 1) router.push(profileHref(locale, nextProfiles[0].uuid));
        if (nextProfiles.length > 1) setIsStagePickerOpen(true);
      })
      .catch(() => setProfiles([]))
      .finally(() => setIsLoading(false));
  };

  const atlasActionClass =
    'bg-accent-strong hover:bg-accent-strong-hover focus-visible:ring-ring inline-flex min-h-11 w-full min-w-0 items-center justify-center gap-2 rounded-lg px-3 text-xs font-bold text-white shadow-sm transition-colors focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:outline-none sm:text-sm';
  const atlasIcon = (
    <span aria-hidden="true" className="material-symbols-outlined text-lg">
      map
    </span>
  );

  return (
    <nav
      aria-label={t('quick_actions')}
      className="border-border relative z-10 mt-auto grid gap-2 border-t p-4 sm:grid-cols-2"
    >
      <Link
        href={entityHref(locale, entity)}
        className="border-border bg-background text-foreground hover:bg-accent focus-visible:ring-ring inline-flex min-h-11 min-w-0 items-center justify-center gap-2 rounded-lg border px-3 text-center text-xs font-bold transition-colors focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:outline-none sm:text-sm"
      >
        <span aria-hidden="true" className="material-symbols-outlined text-lg">
          article
        </span>
        <span className="truncate">
          {t('open_entity_short')}
          <span className="sr-only">: {entity.name}</span>
        </span>
      </Link>
      <div className="relative min-w-0">
        {singleStageHref ? (
          <Link href={singleStageHref} className={atlasActionClass}>
            {atlasIcon}
            <span>
              {t('open_atlas')}
              <span className="sr-only">: {entity.name}</span>
            </span>
          </Link>
        ) : (
          <button
            ref={atlasButtonRef}
            type="button"
            aria-haspopup={opensStagePicker ? 'menu' : undefined}
            aria-expanded={opensStagePicker ? isStagePickerOpen : undefined}
            aria-busy={isLoading}
            aria-describedby={hasNoStage ? unavailableId : undefined}
            disabled={isLoading || hasNoStage}
            onClick={openAtlas}
            className={`${atlasActionClass} disabled:opacity-70 ${isLoading ? 'disabled:cursor-wait' : 'disabled:cursor-not-allowed'}`}
          >
            {atlasIcon}
            <span>{isLoading ? t('loading') : t('open_atlas')}</span>
            {opensStagePicker && !isLoading && (
              <span aria-hidden="true" className="material-symbols-outlined text-base">
                keyboard_arrow_down
              </span>
            )}
          </button>
        )}
        {isStagePickerOpen && profiles && profiles.length > 1 && (
          <div
            role="menu"
            aria-label={t('choose_stage')}
            className="bg-popover text-popover-foreground border-border absolute right-0 bottom-full z-30 mb-2 w-full min-w-64 overflow-hidden rounded-xl border p-1 shadow-2xl sm:w-80"
          >
            <p className="text-muted-foreground px-3 py-2 text-xs font-bold tracking-widest uppercase">
              {t('choose_stage')}
            </p>
            {profiles.map(profile => (
              <Link
                key={profile.uuid}
                role="menuitem"
                href={profileHref(locale, profile.uuid)}
                onClick={() => setIsStagePickerOpen(false)}
                className="hover:bg-accent focus-visible:bg-accent focus-visible:ring-ring flex min-h-11 items-center justify-between gap-3 rounded-lg px-3 py-2 transition-colors focus-visible:ring-2 focus-visible:outline-none"
              >
                <span className="min-w-0">
                  <span className="block truncate text-sm font-semibold">{profileName(profile, locale)}</span>
                  <span className="text-muted-foreground mt-0.5 block text-xs">
                    {[formatPeriod(profile.period_start, profile.period_end), t(`scope_${profile.scope ?? 'general'}`)]
                      .filter(Boolean)
                      .join(' · ')}
                  </span>
                </span>
                <span aria-hidden="true" className="material-symbols-outlined shrink-0 text-lg">
                  arrow_forward
                </span>
              </Link>
            ))}
          </div>
        )}
      </div>
      {hasNoStage && (
        <p id={unavailableId} className="text-muted-foreground col-span-full text-center text-xs">
          {t('atlas_unavailable')}
        </p>
      )}
    </nav>
  );
}
