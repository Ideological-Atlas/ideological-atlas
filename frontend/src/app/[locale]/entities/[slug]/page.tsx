import type { Metadata } from 'next';
import { getTranslations, setRequestLocale } from 'next-intl/server';
import { notFound, permanentRedirect } from 'next/navigation';
import { JsonLd } from '@/components/atoms/JsonLd';
import { Link } from '@/components/atoms/SmartLink';
import { Breadcrumbs } from '@/components/molecules/Breadcrumbs';
import { TestInvitation } from '@/components/molecules/TestInvitation';
import { EntityArticle } from '@/components/organisms/Connected/EntityArticle';
import { TrackView } from '@/components/atoms/TrackView';
import type { EntityView } from '@/lib/client/models/EntityView';
import { comparisonsOf } from '@/lib/comparisons';
import { entityPaths } from '@/lib/entity-links';
import { fetchEntity } from '@/lib/public-api/server';
import { localizedUrl, pageMetadata, toLocale } from '@/lib/seo';

export const revalidate = 3600;
/** Built on the first visit: there are more than a thousand, and most deploys change none. */
export const generateStaticParams = () => [];

type Params = { params: Promise<{ locale: string; slug: string }> };

const SCHEMA_TYPE: Record<string, string> = { figura: 'Person', opinion: 'Person', organizacion: 'Organization' };

function structuredData(entity: EntityView, url: string) {
  const sameAs = [
    ...Object.values(entity.wikipedia_checked ? (entity.wikipedia_urls ?? {}) : {}),
    ...(entity.wikidata_id ? [`https://www.wikidata.org/wiki/${entity.wikidata_id}`] : []),
  ];
  return {
    '@context': 'https://schema.org',
    '@type': SCHEMA_TYPE[entity.entity_type] ?? 'DefinedTerm',
    name: entity.name,
    description: entity.description,
    url,
    ...(entity.aliases?.length && { alternateName: entity.aliases.filter(alias => alias !== entity.name) }),
    ...(entity.image_url && { image: entity.image_url }),
    ...(sameAs.length && { sameAs }),
  };
}

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const { locale: requested, slug } = await params;
  const locale = toLocale(requested);
  const data = await fetchEntity(decodeURIComponent(slug), locale);
  if (!data) return {};
  const t = await getTranslations({ locale, namespace: 'Catalogue' });
  return pageMetadata({
    locale,
    path: entityPaths(data.entity),
    title: t(`entity_seo_${data.entity.entity_type}`, { name: data.entity.name }),
    description: data.entity.description,
    type: SCHEMA_TYPE[data.entity.entity_type] === 'Person' ? 'profile' : 'article',
    image: false,
  });
}

export default async function EntityPage({ params }: Params) {
  const { locale: requested, slug } = await params;
  const locale = toLocale(requested);
  setRequestLocale(locale);
  const requestedKey = decodeURIComponent(slug);
  const data = await fetchEntity(requestedKey, locale);
  if (!data) notFound();
  const { entity } = data;
  const paths = entityPaths(entity);
  if (paths[locale] !== `/entities/${requestedKey}`) permanentRedirect(`/${locale}${paths[locale]}`);

  const [t, tConnected, tCompare] = await Promise.all([
    getTranslations('Catalogue'),
    getTranslations('Connected'),
    getTranslations('Compare'),
  ]);
  const comparisons = comparisonsOf(entity.uuid);
  const profile = data.profiles.find(({ scope }) => scope !== 'thematic') ?? data.profiles[0];
  return (
    <div className="mx-auto w-full max-w-3xl px-5 py-8 md:py-10">
      <TrackView name="entity_viewed" />
      <JsonLd data={structuredData(entity, localizedUrl(locale, paths))} />
      <Breadcrumbs
        items={[{ label: tConnected('encyclopedia'), href: `/${locale}/encyclopedia` }, { label: entity.name }]}
      />
      <EntityArticle data={data}>
        {profile && (
          <TestInvitation
            title={t('compare_with_you', { name: entity.name })}
            text={t('compare_with_you_text')}
            label={t('compare_with_you_button')}
            comparable={{
              href: `/${locale}/profiles/${profile.uuid}`,
              text: t('compare_with_you_answered_text'),
              label: t('compare_with_you_answered_button'),
            }}
          />
        )}
        {comparisons.length > 0 && (
          <section className="space-y-3">
            <h2 className="text-xl font-bold">{t('comparisons_of', { name: entity.name })}</h2>
            <ul className="flex flex-wrap gap-2">
              {comparisons.map(({ a, b, slug: address }) => (
                <li key={address[locale]}>
                  <Link
                    href={`/${locale}/compare/${address[locale]}`}
                    className="border-border hover:border-primary hover:text-primary inline-flex min-h-11 items-center rounded-lg border px-4 text-sm font-semibold transition-colors"
                  >
                    {tCompare('pair_title', { a: a[locale], b: b[locale] })}
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        )}
      </EntityArticle>
    </div>
  );
}
