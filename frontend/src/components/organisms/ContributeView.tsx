import Image from 'next/image';
import { useLocale, useTranslations } from 'next-intl';
import { button } from '@/components/atoms/button-variants';
import { DONATION_URL, REPOSITORY_URL } from '@/lib/brand';
import { budgetPath } from '@/lib/budget';

const COSTS = [
  { id: 'servers', icon: 'dns' },
  { id: 'development', icon: 'code' },
  { id: 'coffee', icon: 'menu_book' },
] as const;

export function ContributeView() {
  const t = useTranslations('ContributePage');
  const locale = useLocale();
  return (
    <div className="mx-auto w-full max-w-5xl px-5 py-14 md:py-24">
      <header className="mx-auto max-w-2xl space-y-4 text-center">
        <h1 className="text-foreground text-4xl font-black tracking-tight md:text-6xl">{t('hero_title')}</h1>
        <p className="text-muted-foreground text-lg leading-relaxed md:text-xl">{t('hero_subtitle')}</p>
      </header>

      <div className="mt-12 grid items-start gap-8 lg:grid-cols-2">
        <div className="space-y-8">
          <section className="bg-card border-border rounded-2xl border p-6 md:p-8">
            <h2 className="mb-4 text-2xl font-bold">{t('why_contribute_title')}</h2>
            <p className="text-muted-foreground leading-relaxed">{t('why_contribute_desc')}</p>
          </section>
          <section className="bg-card border-border rounded-2xl border p-6 md:p-8">
            <h2 className="mb-6 text-xl font-bold">{t('cost_breakdown')}</h2>
            <ul className="space-y-4">
              {COSTS.map(({ id, icon }) => (
                <li key={id} className="bg-secondary/50 flex items-center gap-4 rounded-lg p-3">
                  <span aria-hidden="true" className="material-symbols-outlined text-primary text-2xl">
                    {icon}
                  </span>
                  <span className="font-medium">{t(id)}</span>
                </li>
              ))}
            </ul>
            <a
              href={budgetPath(locale)}
              className="text-primary mt-4 inline-flex min-h-11 items-center font-medium underline underline-offset-4"
            >
              {t('costs_link')}
            </a>
          </section>
        </div>

        <section className="bg-card border-border flex flex-col items-center gap-6 rounded-2xl border p-6 text-center md:p-8">
          <h2 className="text-2xl font-bold">{t('one_time_donation')}</h2>
          <a href={DONATION_URL} target="_blank" rel="noopener noreferrer" className={button({ size: 'lg' })}>
            {t('donate_button')}
          </a>
          <p className="text-muted-foreground text-sm">{t('donate_note')}</p>
          <p className="text-muted-foreground flex w-full items-center gap-3 text-sm">
            <span className="border-border flex-1 border-t" />
            {t('or')}
            <span className="border-border flex-1 border-t" />
          </p>
          <h3 className="text-muted-foreground text-lg font-medium">{t('scan_qr')}</h3>
          <div className="rounded-xl bg-white p-4">
            <Image src="/qr-code.png" alt={t('qr_alt')} width={200} height={200} />
          </div>
          <p className="text-primary text-sm font-medium">{t('thank_you')}</p>
        </section>
      </div>

      <section
        id="open-source"
        className="bg-card border-border mt-8 flex scroll-mt-24 flex-col items-center gap-4 rounded-2xl border p-6 text-center md:p-8"
      >
        <span aria-hidden="true" className="material-symbols-outlined text-primary text-4xl">
          code
        </span>
        <h2 className="text-2xl font-bold">{t('open_source_title')}</h2>
        <p className="text-muted-foreground max-w-2xl leading-relaxed">{t('open_source_desc')}</p>
        <div className="flex flex-wrap justify-center gap-3">
          <a
            href={`${REPOSITORY_URL}/issues`}
            target="_blank"
            rel="noopener noreferrer"
            className={button({ size: 'lg' })}
          >
            {t('open_source_issue')}
          </a>
          <a
            href={REPOSITORY_URL}
            target="_blank"
            rel="noopener noreferrer"
            className={button({ variant: 'secondary', size: 'lg' })}
          >
            {t('open_source_code')}
          </a>
        </div>
        <p className="text-muted-foreground text-sm">{t('open_source_note')}</p>
      </section>
    </div>
  );
}
