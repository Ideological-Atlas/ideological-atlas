import { useTranslations, useLocale } from 'next-intl';
import { Link } from '@/components/atoms/SmartLink';
import { SUPPORT_EMAIL } from '@/lib/brand';
import { budgetPath } from '@/lib/budget';
import { POLITICAL_TEST_PATH, toLocale } from '@/lib/seo';

const LINK_CLASS =
  'hover:text-primary text-muted-foreground inline-flex min-h-11 items-center text-sm transition-colors';

export function Footer() {
  const t = useTranslations('Footer');
  const tCommon = useTranslations('Common');
  const locale = toLocale(useLocale());
  const year = new Date().getFullYear();

  const links = [
    { key: 'political_test', href: `/${locale}${POLITICAL_TEST_PATH[locale]}` },
    { key: 'index', href: `/${locale}/encyclopedia/index` },
    { key: 'compare', href: `/${locale}/compare` },
    { key: 'support', href: `/${locale}/contribute` },
    { key: 'privacy', href: `/${locale}/legal/privacy-policy` },
    { key: 'terms', href: `/${locale}/legal/terms-of-use` },
  ] as const;

  return (
    <footer className="bg-background border-border mt-auto border-t px-5 py-8 text-center">
      <nav aria-label={t('main')} className="mx-auto mb-4 max-w-[960px]">
        <ul className="flex flex-wrap items-center justify-center gap-x-8">
          {links.map(link => (
            <li key={link.key}>
              <Link className={LINK_CLASS} href={link.href}>
                {t(link.key)}
              </Link>
            </li>
          ))}
          <li>
            <a className={LINK_CLASS} href={budgetPath(locale)}>
              {t('costs')}
            </a>
          </li>
          <li>
            <a className={LINK_CLASS} href={`mailto:${SUPPORT_EMAIL}`}>
              {t('contact')}
            </a>
          </li>
        </ul>
      </nav>
      <p className="text-muted-foreground text-sm">
        © {year} {tCommon('ideological_atlas')}. {t('copyright')}
      </p>
    </footer>
  );
}
