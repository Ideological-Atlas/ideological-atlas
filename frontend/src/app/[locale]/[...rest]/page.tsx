import { setRequestLocale } from 'next-intl/server';
import { notFound } from 'next/navigation';

/** Not stored: any mistyped address would leave a page in the cache. */
export const dynamic = 'force-dynamic';

/** Without this route, unknown addresses would skip the translated page of the layout. */
export default async function UnknownPage({ params }: { params: Promise<{ locale: string }> }) {
  setRequestLocale((await params).locale);
  notFound();
}
