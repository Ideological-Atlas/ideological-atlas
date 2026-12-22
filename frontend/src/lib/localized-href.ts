/**
 * Internal address with its language.
 *
 * An address without language is redirected, and Next prefetches that redirect again and again
 * while the link is on screen.
 */
export const localizedHref = (locale: string, href: string): string =>
  /^\/(?!\/|(?:es|en|api)(?:[/?#]|$))/.test(href) ? `/${locale}${href === '/' ? '' : href}` : href;
