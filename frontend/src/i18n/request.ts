import { getRequestConfig } from 'next-intl/server';
import { locale as rootLocale } from 'next/root-params';
import { toLocale } from '@/lib/seo';

export default getRequestConfig(async params => {
  // `params.requestLocale` reads the headers of the request, which a static page made on its
  // first visit cannot do. The segment of the address is known everywhere.
  const locale = toLocale(params.locale ?? (await rootLocale()) ?? '');
  return {
    locale,
    messages: (await import(`../../messages/${locale}.json`)).default,
  };
});
