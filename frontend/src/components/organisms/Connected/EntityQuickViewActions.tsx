'use client';

import { useEffect, useRef, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import type { ProfileSummary } from '@/lib/client/models/ProfileSummary';
import { Link } from '@/components/atoms/SmartLink';
import { formatPeriod } from '@/lib/period';

function profileName(profile: ProfileSummary, locale: string) {
  return locale === 'es' ? profile.name_es : profile.name_en;
}

function profileHref(locale: string, uuid: string) {
  return `/${locale}/profiles/${uuid}`;
}

export function EntityQuickViewActions({ href, profiles }: { href: string; profiles: ProfileSummary[] }) {
  const locale = useLocale();
  const t = useTranslations('Connected');
  const [isStagePickerOpen, setIsStagePickerOpen] = useState(false);
  const pickerRef = useRef<HTMLDivElement>(null);
  const atlasButtonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!isStagePickerOpen) return;

    const closeOnOutsidePointer = (event: PointerEvent) => {
      if (!pickerRef.current?.contains(event.target as Node)) setIsStagePickerOpen(false);
    };
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key !== 'Escape') return;
      event.preventDefault();
      event.stopPropagation();
      setIsStagePickerOpen(false);
      atlasButtonRef.current?.focus({ preventScroll: true });
    };

    document.addEventListener('pointerdown', closeOnOutsidePointer);
    document.addEventListener('keydown', closeOnEscape);
    pickerRef.current?.querySelector<HTMLElement>('[role="menuitem"]')?.focus({ preventScroll: true });
    return () => {
      document.removeEventListener('pointerdown', closeOnOutsidePointer);
      document.removeEventListener('keydown', closeOnEscape);
    };
  }, [isStagePickerOpen]);

  const atlasAction =
    profiles.length === 1 ? (
      <Link
        href={profileHref(locale, profiles[0].uuid)}
        className="bg-accent-strong hover:bg-accent-strong-hover focus-visible:ring-ring inline-flex min-h-12 items-center justify-center gap-2 rounded-xl px-4 text-sm font-bold text-white shadow-sm transition-colors focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:outline-none"
      >
        <span aria-hidden="true" className="material-symbols-outlined text-xl">
          map
        </span>
        {t('open_atlas')}
      </Link>
    ) : profiles.length === 0 ? (
      <button
        type="button"
        disabled
        aria-describedby="atlas-unavailable-help"
        className="bg-accent-strong/40 inline-flex min-h-12 items-center justify-center gap-2 rounded-xl px-4 text-sm font-bold text-white/70"
      >
        <span aria-hidden="true" className="material-symbols-outlined text-xl">
          map
        </span>
        {t('open_atlas')}
      </button>
    ) : (
      <div ref={pickerRef} className="relative">
        <button
          ref={atlasButtonRef}
          type="button"
          aria-haspopup="menu"
          aria-expanded={isStagePickerOpen}
          onClick={() => setIsStagePickerOpen(open => !open)}
          className="bg-accent-strong hover:bg-accent-strong-hover focus-visible:ring-ring inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-xl px-4 text-sm font-bold text-white shadow-sm transition-colors focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:outline-none"
        >
          <span aria-hidden="true" className="material-symbols-outlined text-xl">
            map
          </span>
          {t('open_atlas')}
          <span aria-hidden="true" className="material-symbols-outlined text-lg">
            keyboard_arrow_down
          </span>
        </button>
        {isStagePickerOpen && (
          <div
            role="menu"
            aria-label={t('choose_stage')}
            className="bg-popover text-popover-foreground border-border absolute right-0 bottom-full z-20 mb-2 w-full min-w-64 overflow-hidden rounded-xl border p-1 shadow-2xl sm:w-80"
          >
            <p className="text-muted-foreground px-3 py-2 text-xs font-bold tracking-widest uppercase">
              {t('choose_stage')}
            </p>
            {profiles.map(profile => (
              <Link
                key={profile.uuid}
                role="menuitem"
                tabIndex={-1}
                href={profileHref(locale, profile.uuid)}
                onClick={() => setIsStagePickerOpen(false)}
                className="hover:bg-accent focus-visible:bg-accent focus-visible:ring-ring flex min-h-12 items-center justify-between gap-3 rounded-lg px-3 py-2 transition-colors focus-visible:ring-2 focus-visible:outline-none"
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
    );

  return (
    <nav aria-label={t('quick_actions')} className="border-border mt-2 border-t pt-5">
      <div className="grid gap-3 sm:grid-cols-2">
        <Link
          href={href}
          className="border-border bg-background text-foreground hover:bg-accent focus-visible:ring-ring inline-flex min-h-12 items-center justify-center gap-2 rounded-xl border px-4 text-sm font-bold transition-colors focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:outline-none"
        >
          <span aria-hidden="true" className="material-symbols-outlined text-xl">
            article
          </span>
          {t('open_entity_short')}
        </Link>
        {profiles.length === 0 ? (
          <div className="space-y-2">
            {atlasAction}
            <p id="atlas-unavailable-help" className="text-muted-foreground text-center text-xs">
              {t('atlas_unavailable')}
            </p>
          </div>
        ) : (
          atlasAction
        )}
      </div>
    </nav>
  );
}
