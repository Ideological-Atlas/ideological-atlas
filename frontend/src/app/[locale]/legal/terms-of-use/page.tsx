import { setRequestLocale } from 'next-intl/server';
import Content from './content';

export default async function Page({ params }: { params: Promise<{ locale: string }> }) {
  setRequestLocale((await params).locale);
  return <Content />;
}
