import { AdminDashboard } from '@/components/organisms/admin/AdminDashboard';

export default async function AdminDashboardPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;

  return <AdminDashboard locale={locale} />;
}
