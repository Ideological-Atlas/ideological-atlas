'use client';

import { useLocale, useTranslations } from 'next-intl';
import { usePathname } from 'next/navigation';
import { clsx } from 'clsx';
import { LOCALES, type Locale } from '@/lib/seo';

const LABELS: Record<Locale, string> = { es: 'Español', en: 'English' };
const ONE_YEAR = 31_536_000;

/** The page's own `hreflang` link wins: some addresses differ between languages. */
function translatedAddress(locale: Locale, fallback: string): string {
  const alternate = document.head.querySelector<HTMLLinkElement>(`link[rel="alternate"][hreflang="${locale}"]`);
  const path = alternate ? new URL(alternate.href).pathname : fallback;
  return `${path}${window.location.search}${window.location.hash}`;
}

export function LanguageSwitcher({ className }: { className?: string }) {
  const current = useLocale();
  const pathname = usePathname();
  const t = useTranslations('Navigation');
  return (
    <nav aria-label={t('language')} className={clsx('border-border flex rounded-lg border p-0.5', className)}>
      {LOCALES.map(locale => {
        const fallback = pathname.replace(/^\/(es|en)(?=\/|$)/, `/${locale}`);
        const active = locale === current;
        return (
          // A full navigation: the document language and every message change.
          <a
            key={locale}
            href={fallback}
            hrefLang={locale}
            lang={locale}
            aria-label={LABELS[locale]}
            aria-current={active ? 'true' : undefined}
            onClick={event => {
              if (event.metaKey || event.ctrlKey || event.shiftKey) return;
              event.preventDefault();
              document.cookie = `NEXT_LOCALE=${locale}; path=/; max-age=${ONE_YEAR}; samesite=lax`;
              if (!active) window.location.assign(translatedAddress(locale, fallback));
            }}
            className={clsx(
              'inline-flex min-h-8 min-w-9 items-center justify-center rounded-md px-2 text-xs font-bold uppercase transition-colors',
              active ? 'bg-secondary text-foreground' : 'text-muted-foreground hover:text-foreground',
            )}
          >
            {locale}
          </a>
        );
      })}
    </nav>
  );
}
