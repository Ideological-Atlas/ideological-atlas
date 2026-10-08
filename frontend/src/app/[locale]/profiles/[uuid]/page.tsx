import { ProfileComparison } from '@/components/organisms/Connected/ProfileComparison';

export default async function ProfilePage({
  params,
  searchParams,
}: {
  params: Promise<{ uuid: string }>;
  searchParams: Promise<{ level?: string }>;
}) {
  const { uuid } = await params;
  const { level } = await searchParams;
  return <ProfileComparison uuid={uuid} level={level} />;
}
