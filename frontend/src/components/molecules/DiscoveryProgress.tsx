'use client';

import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { useCatalogueSize } from '@/hooks/useCatalogueSize';

export function DiscoveryProgress({ answered }: { answered: number }) {
  const t = useTranslations('Connected');
  const catalogueSize = useCatalogueSize();
  const [seconds, setSeconds] = useState(0);

  useEffect(() => {
    const start = Date.now();
    const timer = window.setInterval(() => setSeconds(Math.floor((Date.now() - start) / 1000)), 1000);
    return () => window.clearInterval(timer);
  }, []);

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
        <p data-testid="discovery-elapsed" className="text-muted-foreground text-sm tabular-nums">
          {t('progress_working')} · {seconds} s
        </p>
      </div>
      <div
        className="bg-muted mt-4 h-2 overflow-hidden rounded-full"
        role="progressbar"
        aria-label={t('progress_label')}
        aria-valuetext={t('progress_working')}
      >
        <div className="bg-primary h-full w-1/3 rounded-full motion-safe:animate-[comparison-progress_1.6s_ease-in-out_infinite]" />
      </div>
      <p className="mt-4 text-sm">
        {catalogueSize ? t('progress_stage_compare', { count: catalogueSize }) : t('progress_stage_compare_unknown')}
      </p>
      <p className="text-muted-foreground mt-4 text-xs leading-relaxed">{t('progress_answers', { count: answered })}</p>
      <p role="status" className="text-muted-foreground mt-3 text-sm">
        {seconds >= 15 ? t('progress_slow') : t('progress_waiting')}
      </p>
    </section>
  );
}
