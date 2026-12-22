/** Address of an entity page. Pages opened by uuid redirect to the readable one. */
export const entityHref = (locale: string, entity: { uuid: string; slug?: string | null }): string =>
  `/${locale}/entities/${entity.slug || entity.uuid}`;
