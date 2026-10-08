'use client';

import Link from 'next/link';
import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';

import { ADMIN_RESOURCES, ADMIN_RESOURCE_ORDER } from '@/lib/admin/config';
import { adminRequest } from '@/lib/admin/client';

export function AdminDashboard({ locale }: { locale: string }) {
  const t = useTranslations('Connected');
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;

    adminRequest<Record<string, number>>('stats/')
      .then(result => {
        if (active) setCounts(result);
      })
      .catch(caught => {
        if (active) setError(caught instanceof Error ? caught.message : 'Could not load the counts');
      });

    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="flex flex-col gap-6">
      <header>
        <h1 className="text-foreground text-2xl font-semibold">Content panel</h1>
        <p className="text-muted-foreground text-sm">
          Manage the catalog of ideologies, axes, sections and conditioners.
        </p>
      </header>

      {error ? (
        <p className="border-destructive/40 bg-destructive/10 text-destructive rounded-md border px-3 py-2 text-sm">
          {error}
        </p>
      ) : null}

      <div className="grid gap-3 md:grid-cols-3">
        <Link
          href={`/${locale}/admin/connected`}
          className="border-primary bg-card rounded-lg border p-4 md:col-span-3"
        >
          <p className="font-semibold">{t('editorial')}</p>
          <p className="text-muted-foreground mt-2 text-sm">{t('editorial_intro')}</p>
        </Link>
        {ADMIN_RESOURCE_ORDER.map(key => {
          const resource = ADMIN_RESOURCES[key];
          return (
            <Link
              key={key}
              href={`/${locale}/admin/${key}`}
              className="border-border bg-card hover:border-primary rounded-lg border p-4 transition-colors"
            >
              <p className="text-card-foreground text-sm font-semibold">{resource.label}</p>
              <p className="text-muted-foreground mt-1 text-xs">{resource.description}</p>
              <p className="text-primary mt-3 text-2xl font-bold">{counts[key] ?? 0}</p>
            </Link>
          );
        })}
      </div>
    </div>
  );
}
