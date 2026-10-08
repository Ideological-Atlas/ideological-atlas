import { EntityContent } from '@/components/organisms/Connected/EntityContent';

export default async function EntityPage({ params }: { params: Promise<{ uuid: string }> }) {
  const { uuid } = await params;
  return (
    <main className="mx-auto max-w-3xl px-5 py-10">
      <EntityContent uuid={uuid} />
    </main>
  );
}
