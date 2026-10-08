'use client';

import { useTranslations } from 'next-intl';

const workflowSteps = [
  { id: 'answer', icon: 'quiz', tone: 'blue' },
  { id: 'map', icon: 'hub', tone: 'purple' },
  { id: 'discover', icon: 'travel_explore', tone: 'green' },
  { id: 'understand', icon: 'fact_check', tone: 'amber' },
] as const;

const stepToneClasses = {
  blue: 'bg-blue-500/10 text-blue-400',
  purple: 'bg-purple-500/10 text-purple-400',
  green: 'bg-primary/10 text-primary',
  amber: 'bg-amber-500/10 text-amber-400',
} as const;

export function CurrentFeaturesGrid() {
  const t = useTranslations('FeaturesPage');

  return (
    <section className="mb-28">
      <div className="mb-10 max-w-2xl">
        <p className="text-primary mb-3 text-xs font-bold tracking-[0.16em] uppercase">{t('workflow_kicker')}</p>
        <h2 className="text-foreground text-3xl leading-tight font-black tracking-tight md:text-4xl">
          {t('current_title')}
        </h2>
        <p className="text-muted-foreground mt-4 text-lg leading-7">{t('current_subtitle')}</p>
      </div>

      <div className="grid min-w-0 gap-5 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.5fr)]">
        <article className="border-primary/30 bg-primary/[0.06] flex min-w-0 flex-col justify-between rounded-3xl border p-7 md:p-9">
          <div>
            <div className="bg-primary/15 text-primary mb-7 flex h-12 w-12 items-center justify-center rounded-2xl">
              <span className="material-symbols-outlined text-2xl">compare_arrows</span>
            </div>
            <h3 className="text-foreground text-2xl leading-tight font-black">{t('comparison_title')}</h3>
            <p className="text-muted-foreground mt-4 leading-7">{t('comparison_desc')}</p>
          </div>

          <ul className="text-muted-foreground mt-8 space-y-4 text-sm leading-6">
            {(['axes', 'sources', 'scope'] as const).map(point => (
              <li key={point} className="flex gap-3">
                <span className="material-symbols-outlined text-primary mt-0.5 text-lg">check_circle</span>
                <span>{t(`comparison_points.${point}`)}</span>
              </li>
            ))}
          </ul>
        </article>

        <div className="grid min-w-0 gap-4 sm:grid-cols-2">
          {workflowSteps.map((step, index) => (
            <article
              key={step.id}
              className="border-border bg-card group min-w-0 rounded-3xl border p-6 transition-transform duration-200 hover:-translate-y-1 hover:shadow-xl hover:shadow-black/10 md:p-7"
            >
              <div className="mb-8 flex items-center justify-between">
                <div className={`flex h-11 w-11 items-center justify-center rounded-2xl ${stepToneClasses[step.tone]}`}>
                  <span className="material-symbols-outlined text-2xl">{step.icon}</span>
                </div>
                <span className="text-muted-foreground/50 text-3xl leading-none font-black">0{index + 1}</span>
              </div>
              <h3 className="text-foreground text-xl font-bold">{t(`workflow.steps.${step.id}.title`)}</h3>
              <p className="text-muted-foreground mt-3 text-sm leading-6">{t(`workflow.steps.${step.id}.desc`)}</p>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
