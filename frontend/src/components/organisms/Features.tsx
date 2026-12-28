import { useLocale, useTranslations } from 'next-intl';
import { Link } from '@/components/atoms/SmartLink';
import { AnswersLink } from '@/components/molecules/AnswersLink';

const JOURNEY_STEPS = [
  { id: 'respond', icon: 'tune' },
  { id: 'understand', icon: 'menu_book' },
  { id: 'compare', icon: 'compare_arrows' },
] as const;

export function Features() {
  const t = useTranslations('Features');
  const locale = useLocale();

  return (
    <section className="bg-muted flex flex-1 justify-center px-5 py-5 md:px-20 xl:px-40">
      <div className="layout-content-container flex max-w-[1200px] flex-1 flex-col">
        <div className="grid gap-14 px-4 py-20 lg:grid-cols-[minmax(0,0.82fr)_minmax(0,1.18fr)] lg:items-center lg:gap-20 lg:py-28">
          <div className="max-w-xl">
            <p className="text-primary mb-5 text-sm font-bold tracking-[0.16em] uppercase">{t('label')}</p>
            <h2 className="text-foreground max-w-[12ch] text-4xl leading-[1.05] font-black tracking-tight md:text-5xl">
              {t('title')}
            </h2>
            <p className="text-muted-foreground mt-6 max-w-lg text-lg leading-relaxed">{t('subtitle')}</p>

            <div className="mt-5 flex flex-wrap items-center gap-x-6">
              <AnswersLink
                to="atlas"
                label={t('start_link')}
                className="text-primary hover:text-primary-hover focus-visible:outline-primary inline-flex min-h-11 items-center gap-2 rounded-sm text-sm font-bold whitespace-nowrap transition-colors focus-visible:outline-2 focus-visible:outline-offset-4"
              >
                <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                  arrow_forward
                </span>
              </AnswersLink>
              <Link
                href={`/${locale}/encyclopedia`}
                className="text-muted-foreground hover:text-foreground focus-visible:outline-primary inline-flex min-h-11 items-center gap-2 rounded-sm text-sm font-semibold whitespace-nowrap transition-colors focus-visible:outline-2 focus-visible:outline-offset-4"
              >
                {t('explore_link')}
              </Link>
            </div>
          </div>

          <ol
            aria-label={t('steps_label')}
            data-testid="home-journey"
            className="before:bg-border relative flex flex-col gap-10 before:absolute before:top-3 before:bottom-3 before:left-3.5 before:w-px"
          >
            {JOURNEY_STEPS.map(({ id, icon }, index) => (
              <li
                key={id}
                data-testid={`home-journey-step-${id}`}
                className="relative grid grid-cols-[1.75rem_minmax(0,1fr)] gap-4"
              >
                <span
                  aria-hidden="true"
                  className="border-muted bg-primary text-primary-foreground relative z-10 flex size-7 items-center justify-center rounded-full border-4 text-xs font-black"
                >
                  {index + 1}
                </span>
                <div className="min-w-0">
                  <div className="flex items-center gap-3">
                    <span className="text-primary material-symbols-outlined text-[22px]" aria-hidden="true">
                      {icon}
                    </span>
                    <h3 className="text-foreground text-xl leading-tight font-bold">{t(`steps.${id}.title`)}</h3>
                  </div>
                  <p className="text-muted-foreground mt-3 max-w-xl text-base leading-relaxed">
                    {t(`steps.${id}.description`)}
                  </p>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </section>
  );
}
