import { useTranslations } from 'next-intl';
import { button } from '@/components/atoms/button-variants';
import { REPOSITORY_URL, SUPPORT_EMAIL } from '@/lib/brand';
import { InfoGrid } from '@/components/molecules/InfoGrid';

export function ContributeSection() {
  const t = useTranslations('AboutPage');

  const contributeItems = [
    { icon: 'code', title: t('contribute.role_dev'), description: t('contribute.role_dev_desc') },
    { icon: 'school', title: t('contribute.role_research'), description: t('contribute.role_research_desc') },
    { icon: 'palette', title: t('contribute.role_design'), description: t('contribute.role_design_desc') },
    { icon: 'lightbulb', title: t('contribute.role_product'), description: t('contribute.role_product_desc') },
    { icon: 'bar_chart', title: t('contribute.role_data'), description: t('contribute.role_data_desc') },
    { icon: 'translate', title: t('contribute.role_translate'), description: t('contribute.role_translate_desc') },
  ];

  return (
    <section
      id="contribute"
      className="bg-primary text-primary-foreground relative scroll-mt-24 overflow-hidden rounded-3xl px-6 py-16 text-center shadow-2xl"
    >
      <div
        className="absolute inset-0 opacity-10 mix-blend-soft-light"
        style={{ backgroundImage: "url('/noise.svg')" }}
      />
      <div className="relative z-10 mx-auto max-w-4xl">
        <h2 className="mb-6 text-3xl font-black">{t('contribute.title')}</h2>
        <p className="mb-10 text-xl opacity-90">{t('contribute.subtitle')}</p>

        <InfoGrid items={contributeItems} className="mb-10" />

        <div className="flex flex-wrap justify-center gap-3">
          <a
            href={REPOSITORY_URL}
            target="_blank"
            rel="noopener noreferrer"
            className={button({ variant: 'secondary', size: 'lg', className: 'gap-2 shadow-lg' })}
          >
            <span aria-hidden="true" className="material-symbols-outlined">
              code
            </span>
            {t('contribute.code_button')}
          </a>
          <a
            href={`mailto:${SUPPORT_EMAIL}`}
            className={button({ variant: 'secondary', size: 'lg', className: 'gap-2 shadow-lg' })}
          >
            <span aria-hidden="true" className="material-symbols-outlined">
              mail
            </span>
            {t('contribute.button')}
          </a>
        </div>
      </div>
    </section>
  );
}
