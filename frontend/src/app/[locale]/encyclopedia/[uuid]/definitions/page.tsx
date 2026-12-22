import { permanentRedirect } from 'next/navigation';

/** Old address of the entity pages. */
export default async function OldEntityPage({ params }: { params: Promise<{ locale: string; uuid: string }> }) {
  const { locale, uuid } = await params;
  permanentRedirect(`/${locale}/entities/${uuid}`);
}
