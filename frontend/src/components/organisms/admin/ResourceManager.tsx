'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';
import { toast } from 'sonner';
import { Button } from '@/components/atoms/Button';
import { ADMIN_RESOURCES, type AdminResourceKey } from '@/lib/admin/config';
import { adminRequest, fetchAll, type AdminRow } from '@/lib/admin/client';
import { plainText } from '@/lib/admin/search';
import { ResourceForm } from './ResourceForm';
import { ConfirmDialog, inputClass, PanelError, PanelHeader, useAdminErrorText, useAdminLabels } from './shared';

const PAGE = 50;

export function ResourceManager({ resourceKey }: { resourceKey: AdminResourceKey }) {
  const resource = ADMIN_RESOURCES[resourceKey];
  const t = useTranslations('Admin');
  const labels = useAdminLabels();
  const errorText = useAdminErrorText();
  const [rows, setRows] = useState<AdminRow[]>();
  const [failure, setFailure] = useState<unknown>();
  const [version, setVersion] = useState(0);
  const [search, setSearch] = useState('');
  const [shown, setShown] = useState(PAGE);
  const [editing, setEditing] = useState<{ row?: AdminRow }>();
  const [opening, setOpening] = useState<unknown>();
  const [deleting, setDeleting] = useState<AdminRow>();

  useEffect(() => {
    let active = true;
    fetchAll(`${resource.key}/`)
      .then(list => {
        if (!active) return;
        setRows(list);
        setFailure(undefined);
      })
      .catch(caught => {
        if (active) setFailure(caught);
      });
    return () => {
      active = false;
    };
  }, [resource.key, version]);

  const reload = useCallback(() => setVersion(current => current + 1), []);
  const name = (row: AdminRow) => String(row.name ?? row[resource.idField] ?? '');
  const found = useMemo(() => {
    const words = plainText(search).split(/\s+/).filter(Boolean);
    return (rows ?? []).filter(row => {
      const text = plainText([row.name, ...resource.columns.map(column => row[column])].join(' '));
      return words.every(word => text.includes(word));
    });
  }, [rows, search, resource.columns]);

  const edit = async (row: AdminRow) => {
    if (!resource.hasDetail) {
      setEditing({ row });
      return;
    }
    setOpening(row[resource.idField]);
    try {
      setEditing({ row: await adminRequest<AdminRow>(`${resource.key}/${String(row[resource.idField])}/`) });
      setFailure(undefined);
    } catch (caught) {
      setFailure(caught);
    } finally {
      setOpening(undefined);
    }
  };

  const cell = (value: unknown) => {
    if (typeof value === 'boolean') return t(value ? 'yes' : 'no');
    if (value == null || value === '') return '—';
    const text = Array.isArray(value) ? value.join(', ') : labels.option(String(value));
    return text.length > 90 ? `${text.slice(0, 90)}…` : text;
  };

  return (
    <section className="space-y-6">
      <PanelHeader title={t(`resources.${resource.key}`)} description={t(`resources_help.${resource.key}`)}>
        <Button onClick={() => setEditing({})}>{t('add')}</Button>
      </PanelHeader>
      <input
        type="search"
        className={`${inputClass} max-w-md`}
        placeholder={t('search')}
        aria-label={t('search')}
        value={search}
        onChange={event => {
          setSearch(event.target.value);
          setShown(PAGE);
        }}
      />
      <PanelError onRetry={reload}>{failure ? errorText(failure) : ''}</PanelError>
      <div className="border-border overflow-x-auto rounded-lg border">
        <table className="w-full min-w-[640px] text-left text-sm">
          <thead className="bg-secondary text-muted-foreground">
            <tr>
              {['name', ...resource.columns].map(column => (
                <th key={column} scope="col" className="px-4 py-3 font-semibold">
                  {labels.field(column)}
                </th>
              ))}
              <th scope="col" className="px-4 py-3 font-semibold">
                {t('actions')}
              </th>
            </tr>
          </thead>
          <tbody className="divide-border divide-y">
            {found.slice(0, shown).map(row => (
              <tr key={String(row[resource.idField])}>
                <td className="px-4 py-3 font-semibold">{name(row)}</td>
                {resource.columns.map(column => (
                  <td key={column} className="text-muted-foreground px-4 py-3">
                    {cell(row[column])}
                  </td>
                ))}
                <td className="px-4 py-3">
                  <div className="flex gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      isLoading={opening === row[resource.idField]}
                      loadingText={t('loading')}
                      onClick={() => void edit(row)}
                      aria-label={t('edit_named', { name: name(row) })}
                    >
                      {t('edit')}
                    </Button>
                    <Button
                      size="sm"
                      variant="destructive"
                      onClick={() => setDeleting(row)}
                      aria-label={t('delete_named', { name: name(row) })}
                    >
                      {t('delete')}
                    </Button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!found.length && (
          <p className="text-muted-foreground p-6 text-center text-sm">
            {t(rows ? 'no_records' : failure ? 'not_loaded' : 'loading')}
          </p>
        )}
      </div>
      {!!found.length && (
        <div className="text-muted-foreground flex flex-wrap items-center gap-4 text-sm">
          <span>{t('showing', { shown: Math.min(shown, found.length), total: found.length })}</span>
          {found.length > shown && (
            <Button variant="outline" onClick={() => setShown(current => current + PAGE)}>
              {t('show_more')}
            </Button>
          )}
        </div>
      )}
      {editing && (
        <ResourceForm
          resource={resource}
          row={editing.row}
          onClose={() => setEditing(undefined)}
          onSaved={() => {
            setEditing(undefined);
            toast.success(t('saved'));
            reload();
          }}
        />
      )}
      {deleting && (
        <ConfirmDialog
          title={t('delete_title', { name: name(deleting) })}
          action={t('delete')}
          onConfirm={async () => {
            await adminRequest(`${resource.key}/${String(deleting[resource.idField])}/`, { method: 'DELETE' });
            toast.success(t('deleted'));
            reload();
          }}
          onClose={() => setDeleting(undefined)}
        >
          <p>{t('delete_help')}</p>
        </ConfirmDialog>
      )}
    </section>
  );
}
