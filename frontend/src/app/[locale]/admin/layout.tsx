import { redirect } from 'next/navigation';

import { AdminNav } from '@/components/organisms/admin/AdminNav';
import { AdminSession } from '@/components/organisms/admin/AdminSession';
import { fetchCurrentUser } from '@/lib/admin/api';
import { NO_INDEX } from '@/lib/seo';

export const metadata = NO_INDEX;

export default async function AdminLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  const user = await fetchCurrentUser();

  if (typeof user === 'string') return <AdminSession state={user} />;
  if (!user.is_superuser) redirect(`/${locale}/atlas`);

  return (
    <div className="mx-auto w-full max-w-6xl space-y-8 px-4 py-8">
      <AdminNav />
      {children}
    </div>
  );
}
