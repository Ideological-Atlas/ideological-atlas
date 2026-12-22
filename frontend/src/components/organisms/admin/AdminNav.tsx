'use client';

import Link from 'next/link';
import { useLocale, useTranslations } from 'next-intl';
import { usePathname } from 'next/navigation';
import { cn } from '@/lib/utils';

const PAGES = [
  { path: '', label: 'nav_summary' },
  { path: '/users', label: 'nav_users' },
  { path: '/history', label: 'nav_history' },
  { path: '/connected', label: 'nav_catalogue' },
] as const;

export function AdminNav() {
  const t = useTranslations('Admin');
  const base = `/${useLocale()}/admin`;
  const pathname = usePathname();

  return (
    <nav aria-label={t('nav_label')} className="border-border flex gap-1 overflow-x-auto border-b">
      {PAGES.map(({ path, label }) => {
        const current = pathname === base + path;
        return (
          <Link
            key={path}
            href={base + path}
            aria-current={current ? 'page' : undefined}
            className={cn(
              'shrink-0 border-b-2 px-4 py-3 text-sm font-semibold transition-colors',
              current
                ? 'border-primary text-primary'
                : 'text-muted-foreground hover:text-foreground border-transparent',
            )}
          >
            {t(label)}
          </Link>
        );
      })}
    </nav>
  );
}
