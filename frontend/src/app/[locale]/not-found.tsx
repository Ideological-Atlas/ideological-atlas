import type { Metadata } from 'next';
import { useLocale, useTranslations } from 'next-intl';
import { getTranslations } from 'next-intl/server';
import { Link } from '@/components/atoms/SmartLink';
import { button } from '@/components/atoms/button-variants';

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations('NotFound');
  return { title: t('seo_title'), robots: { index: false } };
}

export default function NotFound() {
  const t = useTranslations('NotFound');
  const locale = useLocale();
  return (
    <div className="mx-auto flex w-full max-w-2xl flex-1 flex-col items-start justify-center gap-5 px-5 py-24">
      <p className="text-primary text-7xl font-black tracking-tighter">404</p>
      <h1 className="text-3xl font-black tracking-tight md:text-4xl">{t('title')}</h1>
      <p className="text-muted-foreground text-lg">{t('text')}</p>
      <div className="mt-2 flex flex-wrap gap-3">
        <Link href={`/${locale}`} className={button({ size: 'lg' })}>
          {t('home')}
        </Link>
        <Link href={`/${locale}/encyclopedia`} className={button({ variant: 'outline', size: 'lg' })}>
          {t('encyclopedia')}
        </Link>
      </div>
    </div>
  );
}
