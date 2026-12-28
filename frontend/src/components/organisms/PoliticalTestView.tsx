import { useLocale, useTranslations } from 'next-intl';
import { JsonLd } from '@/components/atoms/JsonLd';
import { Link } from '@/components/atoms/SmartLink';
import { button } from '@/components/atoms/button-variants';
import { AnswersLink } from '@/components/molecules/AnswersLink';
import { COMPARISONS } from '@/lib/comparisons';
import { toLocale } from '@/lib/seo';

const STEPS = [1, 2, 3] as const;
const QUESTIONS = [1, 2, 3, 4, 5] as const;
const COMPARISONS_SHOWN = 6;

export function PoliticalTestView() {
  const t = useTranslations('PoliticalTest');
  const tCompare = useTranslations('Compare');
  const tCatalogue = useTranslations('Catalogue');
  const locale = toLocale(useLocale());
  const linkClass =
    'border-border hover:border-primary hover:text-primary inline-flex min-h-11 items-center rounded-lg border px-4 text-sm font-semibold transition-colors';
  return (
    <div className="mx-auto w-full max-w-4xl px-5 py-12 md:py-20">
      <JsonLd
        data={{
          '@context': 'https://schema.org',
          '@type': 'FAQPage',
          mainEntity: QUESTIONS.map(n => ({
            '@type': 'Question',
            name: t(`faq_${n}_q`),
            acceptedAnswer: { '@type': 'Answer', text: t(`faq_${n}_a`) },
          })),
        }}
      />
      <header className="max-w-3xl">
        <h1 className="text-4xl leading-[1.08] font-black tracking-tight text-balance md:text-6xl">{t('title')}</h1>
        <p className="text-muted-foreground mt-6 text-lg leading-relaxed md:text-xl">{t('intro')}</p>
        <div className="mt-8 flex flex-wrap gap-3">
          <AnswersLink to="affinities" label={t('start')} className={button({ size: 'lg' })} />
          <AnswersLink to="atlas" label={t('full')} className={button({ variant: 'outline', size: 'lg' })} />
        </div>
      </header>

      <section className="mt-16 md:mt-24">
        <h2 className="text-3xl font-black tracking-tight">{t('how_title')}</h2>
        <ol className="mt-8 grid gap-8 md:grid-cols-3">
          {STEPS.map(n => (
            <li key={n}>
              <h3 className="flex items-baseline gap-3 text-lg font-bold">
                <span aria-hidden="true" className="text-primary text-2xl font-black">
                  {n}
                </span>
                {t(`how_${n}_title`)}
              </h3>
              <p className="text-muted-foreground mt-2 leading-relaxed">{t(`how_${n}_text`)}</p>
            </li>
          ))}
        </ol>
      </section>

      <section className="mt-16 max-w-3xl md:mt-24">
        <h2 className="text-3xl font-black tracking-tight">{t('why_title')}</h2>
        <p className="text-muted-foreground mt-5 text-lg leading-relaxed">{t('why_text')}</p>
      </section>

      <section className="mt-16 max-w-3xl md:mt-24">
        <h2 className="text-3xl font-black tracking-tight">{t('faq_title')}</h2>
        <dl className="mt-6">
          {QUESTIONS.map(n => (
            <div key={n} className="border-border border-b py-5">
              <dt className="text-lg font-bold">{t(`faq_${n}_q`)}</dt>
              <dd className="text-muted-foreground mt-2 leading-relaxed">{t(`faq_${n}_a`)}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section className="mt-16 md:mt-24">
        <h2 className="text-2xl font-bold">{t('browse_title')}</h2>
        <ul className="mt-5 flex flex-wrap gap-2">
          <li>
            <Link href={`/${locale}/encyclopedia/index`} className={linkClass}>
              {tCatalogue('index_link')}
            </Link>
          </li>
          {COMPARISONS.slice(0, COMPARISONS_SHOWN).map(({ a, b, slug }) => (
            <li key={slug[locale]}>
              <Link href={`/${locale}/compare/${slug[locale]}`} className={linkClass}>
                {tCompare('pair_title', { a: a[locale], b: b[locale] })}
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
