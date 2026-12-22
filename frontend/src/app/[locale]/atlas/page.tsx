import { AtlasView } from '@/components/organisms/Atlas/AtlasView';
import { getTranslations } from 'next-intl/server';
import { pageMetadata } from '@/lib/seo';
import type { Metadata } from 'next';

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: 'Atlas' });

  return pageMetadata({
    locale,
    path: '/atlas',
    title: t('page_title'),
    description: t('header_description'),
    index: false,
  });
}

export default function AtlasPage() {
  return (
    <div className="bg-background min-h-screen">
      <AtlasView />
    </div>
  );
}
