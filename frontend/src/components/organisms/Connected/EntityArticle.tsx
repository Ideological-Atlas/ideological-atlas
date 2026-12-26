import { AtlasMedia } from '@/components/molecules/AtlasMedia';
import { useLocale, useTranslations } from 'next-intl';
import { Link } from '@/components/atoms/SmartLink';
import type { EntityDetail } from '@/lib/client/models/EntityDetail';
import { entityHref } from '@/lib/entity-links';
import type { EntityView } from '@/lib/client/models/EntityView';
import type { Source } from '@/lib/client/models/Source';
import { SUPPORT_EMAIL } from '@/lib/brand';
import { formatPeriod } from '@/lib/period';
import { EntityPerspectives } from './EntityPerspectives';
import { SourceList } from '@/components/molecules/SourceList';
import { EntityQuickViewActions } from './EntityQuickViewActions';

function EntityImage({ entity, priority }: { entity: EntityView; priority: boolean }) {
  return (
    <div
      className={`bg-muted relative flex h-56 items-center justify-center overflow-hidden rounded-xl ${entity.media?.role === 'portrait' ? 'mx-auto w-56 max-w-full' : ''}`}
    >
      <AtlasMedia
        entity={entity}
        priority={priority}
        sizes={entity.media?.role === 'portrait' ? '224px' : '(min-width: 768px) 728px, 100vw'}
      />
    </div>
  );
}

export function EntityLinks({ entity }: { entity: EntityView }) {
  const locale = useLocale();
  const t = useTranslations('Connected');
  const links = entity.wikipedia_urls ?? {};
  const language = links[locale] ? locale : Object.keys(links)[0];
  const media = entity.media;
  return (
    <div className="space-y-3 text-sm">
      {language && entity.wikipedia_checked && (
        <a
          href={links[language]}
          target="_blank"
          rel="noopener noreferrer"
          className="text-primary inline-flex items-center gap-2 underline underline-offset-4"
        >
          {t('wikipedia')}
          {language !== locale ? ` (${language.toUpperCase()})` : ''}{' '}
          <span className="text-muted-foreground text-xs">{t('new_tab')} ↗︎</span>
        </a>
      )}
      {media && (
        <details className="text-muted-foreground rounded-lg border p-3">
          <summary className="cursor-pointer">{t('image_credits')}</summary>
          <div className="mt-2 space-y-2 break-words">
            <p>
              {media.role === 'editorial'
                ? locale === 'es'
                  ? 'Ilustración editorial; no es un emblema oficial.'
                  : 'Editorial illustration; not an official emblem.'
                : media.role === 'portrait'
                  ? locale === 'es'
                    ? media.style === 'silhouette'
                      ? 'Silueta de la persona. Consulta su procedencia y modificaciones a continuación.'
                      : 'Fotografía conservada como referencia; no es la imagen final del atlas.'
                    : media.style === 'silhouette'
                      ? 'Silhouette of the person. See its provenance and modifications below.'
                      : 'Photograph retained as a reference; not the final atlas image.'
                  : locale === 'es'
                    ? media.style === 'adapted-symbol'
                      ? 'Marca o emblema real recreado en estilo editorial; no es el archivo oficial.'
                      : 'Símbolo documentado. Comprueba el periodo en su procedencia.'
                    : media.style === 'adapted-symbol'
                      ? 'Real mark or emblem recreated in the editorial style; it is not the official file.'
                      : 'Documented symbol. Check the period in its provenance.'}
            </p>
            <p>
              {media.author} · {media.license}
            </p>
            <p>{media.modifications}</p>
            <a className="text-primary underline" href={media.source_url} target="_blank" rel="noopener noreferrer">
              {t('image_original')} ↗︎
            </a>
            {media.license_url && (
              <a
                className="text-primary ml-4 underline"
                href={media.license_url}
                target="_blank"
                rel="noopener noreferrer"
              >
                {t('license')} ↗︎
              </a>
            )}
          </div>
        </details>
      )}
    </div>
  );
}

export function Sources({ sources }: { sources: Source[] }) {
  const t = useTranslations('Connected');
  return (
    <section id="sources" className="space-y-4 border-t pt-5">
      <h2 className="text-xl font-bold">{t('sources')}</h2>
      {sources.length ? (
        <SourceList sources={sources} tone="panel" />
      ) : (
        <p className="text-muted-foreground text-sm">{t('sources_empty')}</p>
      )}
    </section>
  );
}

/** An entity on its page and in the quick view. Works on the server and in the browser. */
export function EntityArticle({
  data,
  quick = false,
  children,
}: {
  data: EntityDetail;
  quick?: boolean;
  children?: React.ReactNode;
}) {
  const locale = useLocale() === 'en' ? 'en' : 'es';
  const t = useTranslations('Connected');
  const entity = data.entity;
  const aliases = [...new Set(entity.aliases)].filter(alias => alias !== entity.name);
  const perspectives = {
    neutral: entity[`description_neutral_${locale}`] || entity.description,
    supporter: entity[`description_supporter_${locale}`] || '',
    detractor: entity[`description_detractor_${locale}`] || '',
  };
  return (
    <article className="space-y-6">
      <EntityImage entity={entity} priority={!quick} />
      <div className="space-y-3">
        <p className="text-primary text-sm font-semibold">{t(`category_${entity.entity_type}`)}</p>
        {quick ? (
          <h2 className="text-3xl font-bold">{entity.name}</h2>
        ) : (
          <h1 className="text-3xl font-bold">{entity.name}</h1>
        )}
        <EntityPerspectives texts={perspectives} />
        {aliases.length > 0 && (
          <p className="text-muted-foreground text-sm">
            {t('aliases')}: {aliases.join(' · ')}
          </p>
        )}
      </div>
      <EntityLinks entity={entity} />
      {entity.entity_type === 'opinion' && (
        <aside className="border-border bg-card text-muted-foreground rounded-xl border p-4 text-sm leading-relaxed">
          {t.rich('opinion_note', {
            mail: chunks => (
              <a href={`mailto:${SUPPORT_EMAIL}`} className="text-primary underline underline-offset-4">
                {chunks}
              </a>
            ),
          })}
        </aside>
      )}
      <section className="space-y-3">
        <h2 className="text-xl font-bold">{t('profiles')}</h2>
        {data.profiles.length ? (
          data.profiles.map(profile => (
            <Link
              key={profile.uuid}
              href={`/${locale}/profiles/${profile.uuid}`}
              className="border-border bg-card hover:border-primary hover:bg-accent/40 focus-visible:ring-ring group block rounded-xl border p-4 transition-colors focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:outline-none"
            >
              <span className="flex items-start justify-between gap-3">
                <span className="min-w-0 font-semibold">{locale === 'es' ? profile.name_es : profile.name_en}</span>
                <span
                  aria-hidden="true"
                  className="material-symbols-outlined text-primary shrink-0 text-xl transition-transform group-hover:translate-x-0.5"
                >
                  arrow_forward
                </span>
              </span>
              <span className="text-muted-foreground mt-1 block text-sm">
                {[formatPeriod(profile.period_start, profile.period_end), t(`scope_${profile.scope ?? 'general'}`)]
                  .filter(Boolean)
                  .join(' · ')}
              </span>
              <span className="text-primary mt-3 inline-flex items-center gap-1 text-xs font-bold tracking-wide uppercase">
                {t('open_atlas')}
                <span aria-hidden="true" className="material-symbols-outlined text-base">
                  map
                </span>
              </span>
            </Link>
          ))
        ) : (
          <p className="text-muted-foreground text-sm">
            {t(entity.entity_type === 'opinion' ? 'no_profiles_opinion' : 'no_profiles')}
          </p>
        )}
      </section>
      {children}
      {data.relations.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-xl font-bold">{t('relations')}</h2>
          {data.relations.map(({ relation, entity: other, direction }) => (
            <Link
              key={relation.uuid}
              href={entityHref(locale, other)}
              className="border-border hover:border-primary block rounded-xl border p-4 text-sm"
            >
              <span className="text-muted-foreground">
                {t(
                  relation.relation_type === 'advocated_by' &&
                    direction === 'incoming' &&
                    entity.entity_type === 'opinion'
                    ? 'relation_advocates'
                    : `relation_${relation.relation_type}_${direction}`,
                )}
              </span>{' '}
              <span className="font-semibold">{other.name} →</span>
            </Link>
          ))}
        </section>
      )}
      <Sources sources={data.sources} />
      {quick && <EntityQuickViewActions href={entityHref(locale, entity)} profiles={data.profiles} />}
    </article>
  );
}
