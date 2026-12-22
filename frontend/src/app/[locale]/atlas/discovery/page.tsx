import { DiscoveryView } from '@/components/organisms/Atlas/DiscoveryView';
import { pageMetadata } from '@/lib/seo';
import type { Metadata } from 'next';
import { getTranslations } from 'next-intl/server';

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: 'Atlas' });
  return pageMetadata({
    locale,
    path: '/atlas/discovery',
    title: t('discovery_title'),
    description: t('header_description'),
    index: false,
  });
}

export default function DiscoveryPage() {
  return (
    <div className="bg-background min-h-screen">
      <DiscoveryView />
    </div>
  );
}
