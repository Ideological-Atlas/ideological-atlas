import type { Metadata } from 'next';
import { getTranslations, setRequestLocale } from 'next-intl/server';
import { Link } from '@/components/atoms/SmartLink';
import { Breadcrumbs } from '@/components/molecules/Breadcrumbs';
import { COMPARISON_GROUPS, COMPARISONS } from '@/lib/comparisons';
import { pageMetadata, toLocale } from '@/lib/seo';

type Params = { params: Promise<{ locale: string }> };

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: 'Compare' });
  return pageMetadata({ locale, path: '/compare', title: t('seo_title'), description: t('seo_description') });
}

export default async function ComparisonsPage({ params }: Params) {
  const locale = toLocale((await params).locale);
  setRequestLocale(locale);
  const t = await getTranslations('Compare');
  return (
    <div className="mx-auto w-full max-w-5xl px-5 py-8 md:py-10">
      <Breadcrumbs items={[{ label: t('title') }]} />
      <header className="max-w-2xl space-y-3">
        <h1 className="text-4xl font-black tracking-tight">{t('title')}</h1>
        <p className="text-muted-foreground text-lg leading-relaxed">{t('intro')}</p>
      </header>
      {COMPARISON_GROUPS.map(group => (
        <section key={group} className="mt-10">
          <h2 className="mb-4 text-2xl font-bold">{t(`group_${group}`)}</h2>
          <ul className="grid gap-x-6 sm:grid-cols-2 lg:grid-cols-3">
            {COMPARISONS.filter(comparison => comparison.group === group).map(({ a, b, slug }) => (
              <li key={slug[locale]}>
                <Link
                  href={`/${locale}/compare/${slug[locale]}`}
                  className="border-border hover:text-primary flex min-h-12 items-center border-b py-2 font-medium transition-colors"
                >
                  {t('pair_title', { a: a[locale], b: b[locale] })}
                </Link>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
