import { redirect } from 'next/navigation';
import type { Metadata } from 'next';
import { getTranslations } from 'next-intl/server';

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: 'Encyclopedia' });
  return {
    title: `${t('title')} - Definitions | Ideological Atlas`,
  };
}

export default async function IdeologyDefinitionsPage({
  params,
}: {
  params: Promise<{ locale: string; uuid: string }>;
}) {
  const { locale, uuid } = await params;
  redirect(`/${locale}/entities/${uuid}`);
}
