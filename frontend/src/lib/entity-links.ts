/** Address of an entity page. Pages opened by uuid redirect to the readable one. */
export const entityHref = (locale: string, entity: { uuid: string; slug?: string | null }): string =>
  `/${locale}/entities/${entity.slug || entity.uuid}`;

/** The readable address of an entity in each language, or the uuid while the API sends no slugs. */
export const entityPaths = (entity: { uuid: string; slugs?: { es: string; en: string } | null }) => ({
  es: `/entities/${entity.slugs?.es ?? entity.uuid}`,
  en: `/entities/${entity.slugs?.en ?? entity.uuid}`,
});
