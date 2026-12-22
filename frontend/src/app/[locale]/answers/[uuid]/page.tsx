import type { Metadata } from 'next';
import { getTranslations } from 'next-intl/server';
import { PublicAtlasView } from '@/components/organisms/Atlas/PublicAtlasView';
import { pageMetadata } from '@/lib/seo';
import { sharedResultAuthor } from '@/lib/shared-result';

type Params = { params: Promise<{ locale: string; uuid: string }> };

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const { locale, uuid } = await params;
  const t = await getTranslations({ locale, namespace: 'Share' });
  const username = await sharedResultAuthor(uuid);
  return pageMetadata({
    locale,
    path: `/answers/${uuid}`,
    title: username ? t('preview_title_named', { username }) : t('preview_title'),
    description: t('preview_description'),
    index: false,
    image: false,
  });
}

export default async function PublicAnswerPage({ params }: Params) {
  const { uuid } = await params;
  return <PublicAtlasView uuid={uuid} />;
}
