'use client';

import { useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';
import { useCatalogueSize } from '@/hooks/useCatalogueSize';
import { usePrefersReducedMotion } from '@/hooks/usePrefersReducedMotion';

/** Stages the comparison actually goes through; the bar never claims more than that. */
const STAGE_KEYS = ['answers', 'compare', 'score'] as const;
const STAGE_DELAYS = [0, 400, 1100];
const SOFT_LIMIT = 96;

export function DiscoveryProgress({ answered }: { answered: number }) {
  const t = useTranslations('Connected');
  const catalogueSize = useCatalogueSize();
  const reducedMotion = usePrefersReducedMotion();
  const [elapsed, setElapsed] = useState(0);

  useEffect(() => {
    const start = Date.now();
    const timer = window.setInterval(() => setElapsed(Date.now() - start), 120);
    return () => window.clearInterval(timer);
  }, []);

  const percent = useMemo(() => {
    if (reducedMotion) return undefined;
    // Asymptotic progress: it keeps advancing while the request runs and never fakes completion.
    return Math.min(SOFT_LIMIT, Math.round(6 + (SOFT_LIMIT - 6) * (1 - Math.exp(-elapsed / 1100))));
  }, [elapsed, reducedMotion]);

  const activeStage = STAGE_DELAYS.filter(delay => elapsed >= delay).length - 1;
  const seconds = Math.floor(elapsed / 1000);
  const stageLabel = (stage: (typeof STAGE_KEYS)[number]) =>
    stage === 'compare'
      ? catalogueSize
        ? t('progress_stage_compare', { count: catalogueSize })
        : t('progress_stage_compare_unknown')
      : t(`progress_stage_${stage}`);

  return (
    <section
      data-testid="discovery-progress"
      aria-labelledby="discovery-progress-title"
      className="border-border bg-card rounded-xl border p-5"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="discovery-progress-title" className="text-base font-semibold">
          {t('progress_title')}
        </h2>
        <p className="text-muted-foreground text-sm tabular-nums">
          {percent === undefined ? t('progress_working') : `${percent}% · ${seconds} s`}
        </p>
      </div>
      <div
        className="bg-muted mt-4 h-2 overflow-hidden rounded-full"
        role="progressbar"
        aria-label={t('progress_label')}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={percent}
        aria-valuetext={percent === undefined ? t('progress_working') : `${percent}%`}
      >
        <div
          className="bg-primary h-full rounded-full transition-[width] duration-200 ease-out motion-reduce:transition-none"
          style={{ width: percent === undefined ? '30%' : `${percent}%` }}
        />
      </div>
      <ol className="mt-4 space-y-2 text-sm">
        {STAGE_KEYS.map((stage, index) => {
          const done = index < activeStage;
          const active = index === activeStage;
          return (
            <li key={stage} className="flex items-start gap-3">
              <span
                aria-hidden="true"
                className={`material-symbols-outlined mt-0.5 text-base ${
                  done ? 'text-primary' : active ? 'text-foreground' : 'text-muted-foreground'
                }`}
              >
                {done ? 'check_circle' : active ? 'progress_activity' : 'radio_button_unchecked'}
              </span>
              <span
                aria-current={active ? 'step' : undefined}
                className={done || active ? 'text-foreground' : 'text-muted-foreground'}
              >
                {stageLabel(stage)}
              </span>
            </li>
          );
        })}
      </ol>
      <p className="text-muted-foreground mt-4 text-xs leading-relaxed">{t('progress_answers', { count: answered })}</p>
      <p aria-live="polite" className="sr-only">
        {stageLabel(STAGE_KEYS[Math.max(activeStage, 0)])}
      </p>
    </section>
  );
}
