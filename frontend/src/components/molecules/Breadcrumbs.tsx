import { useLocale, useTranslations } from 'next-intl';
import { JsonLd } from '@/components/atoms/JsonLd';
import { Link } from '@/components/atoms/SmartLink';
import { SITE_URL } from '@/lib/seo';

/** `items` go from the section to the current page, which is the last one and has no link. */
export function Breadcrumbs({ items }: { items: Array<{ label: string; href?: string }> }) {
  const t = useTranslations('Common');
  const locale = useLocale();
  const trail = [{ label: t('home'), href: `/${locale}` }, ...items];
  return (
    <nav aria-label={t('breadcrumb')} className="text-muted-foreground mb-6 text-sm">
      <ol className="flex flex-wrap items-center gap-x-2 gap-y-1">
        {trail.map(({ label, href }, index) => (
          <li key={label} className="flex min-w-0 items-center gap-2">
            {index > 0 && <span aria-hidden="true">/</span>}
            {href ? (
              <Link href={href} className="hover:text-primary rounded-sm underline-offset-4 hover:underline">
                {label}
              </Link>
            ) : (
              <span aria-current="page" className="text-foreground font-medium">
                {label}
              </span>
            )}
          </li>
        ))}
      </ol>
      <JsonLd
        data={{
          '@context': 'https://schema.org',
          '@type': 'BreadcrumbList',
          itemListElement: trail.map(({ label, href }, index) => ({
            '@type': 'ListItem',
            position: index + 1,
            name: label,
            ...(href && { item: `${SITE_URL}${href}` }),
          })),
        }}
      />
    </nav>
  );
}
