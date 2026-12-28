import { useTranslations, useLocale } from 'next-intl';
import { Link } from '@/components/atoms/SmartLink';
import { POLITICAL_TEST_PATH, toLocale } from '@/lib/seo';

export function CTA() {
  const t = useTranslations('CTA');
  const locale = useLocale();

  return (
    <section className="flex flex-1 justify-center px-5 py-5 md:px-20 xl:px-40">
      <div className="layout-content-container flex max-w-[960px] flex-1 flex-col">
        <div
          data-testid="home-cta"
          className="border-border bg-card mt-10 grid gap-8 rounded-3xl border px-6 py-10 sm:px-10 sm:py-12 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-center lg:gap-12"
        >
          <div className="max-w-2xl">
            <h2 className="text-foreground text-3xl leading-tight font-black tracking-tight md:text-4xl">
              {t('title')}
            </h2>
            <p className="text-muted-foreground mt-4 text-lg leading-relaxed">{t('text')}</p>
          </div>

          <div className="flex flex-col items-center gap-4">
            <Link
              href={`/${locale}/test`}
              className="bg-primary text-primary-foreground hover:bg-primary-hover focus-visible:outline-primary inline-flex h-12 w-full items-center justify-center rounded-lg px-8 text-base font-bold whitespace-nowrap shadow-sm transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 lg:w-auto lg:min-w-[190px]"
            >
              {t('button')}
            </Link>
            <Link
              href={`/${locale}${POLITICAL_TEST_PATH[toLocale(locale)]}`}
              className="text-primary -my-3 inline-flex min-h-11 items-center rounded-sm text-sm font-semibold underline-offset-4 hover:underline"
            >
              {t('secondary')}
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
