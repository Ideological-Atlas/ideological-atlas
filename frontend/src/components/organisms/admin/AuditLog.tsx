'use client';

import { useCallback, useEffect, useState } from 'react';
import { useFormatter, useTranslations } from 'next-intl';
import { toast } from 'sonner';
import { Button } from '@/components/atoms/Button';
import { adminRequest } from '@/lib/admin/client';
import { ConfirmDialog, inputClass, PanelError, PanelHeader, useAdminErrorText, useAdminLabels } from './shared';

type Entry = {
  id: string;
  timestamp: string;
  actor: string | null;
  action: string;
  entity: string;
  entity_uuid: string;
  revertible: boolean;
};

const PAGE = 50;
const MOST = 500;
const KINDS = [
  'entities',
  'profiles',
  'relations',
  'sources',
  'ideology',
  'axis',
  'section',
  'complexity',
  'conditioner',
  'tag',
  'religion',
  'country',
  'region',
  'user',
];

export function AuditLog() {
  const t = useTranslations('Admin');
  const format = useFormatter();
  const labels = useAdminLabels();
  const errorText = useAdminErrorText();
  const [entity, setEntity] = useState('');
  const [limit, setLimit] = useState(PAGE);
  const [version, setVersion] = useState(0);
  const [entries, setEntries] = useState<Entry[]>();
  const [failure, setFailure] = useState<unknown>();
  const [undoing, setUndoing] = useState<Entry>();

  useEffect(() => {
    let active = true;
    const params = new URLSearchParams({ limit: String(limit), ...(entity && { entity }) });
    adminRequest<{ results: Entry[] }>(`audit/?${params}`)
      .then(page => {
        if (!active) return;
        setEntries(page.results);
        setFailure(undefined);
      })
      .catch(caught => {
        if (active) setFailure(caught);
      });
    return () => {
      active = false;
    };
  }, [entity, limit, version]);

  const reload = useCallback(() => setVersion(current => current + 1), []);
  const undo = async (entry: Entry) => {
    await adminRequest(`audit/${entry.id}/revert/`, { method: 'POST' });
    toast.success(t('undone'));
    reload();
  };
  const when = (entry: Entry) =>
    format.dateTime(new Date(entry.timestamp), { dateStyle: 'medium', timeStyle: 'short' });

  return (
    <section className="space-y-6">
      <PanelHeader title={t('nav_history')} description={t('history_help')}>
        <select
          className={inputClass}
          aria-label={t('history_filter')}
          value={entity}
          onChange={event => {
            setEntity(event.target.value);
            setLimit(PAGE);
          }}
        >
          <option value="">{t('history_all')}</option>
          {KINDS.map(kind => (
            <option key={kind} value={kind}>
              {labels.option(kind)}
            </option>
          ))}
        </select>
      </PanelHeader>
      <PanelError onRetry={reload}>{failure ? errorText(failure) : ''}</PanelError>
      <ul className="divide-border border-border divide-y rounded-lg border">
        {entries?.map(entry => (
          <li key={entry.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-sm">
            <div className="min-w-0">
              <p>
                <span className="font-semibold">
                  {t.has(`actions_done.${entry.action}`) ? t(`actions_done.${entry.action}`) : entry.action}
                </span>{' '}
                · {labels.option(entry.entity)}
              </p>
              <p className="text-muted-foreground break-words">
                {when(entry)} · {entry.actor ?? '—'} · <code className="text-xs">{entry.entity_uuid}</code>
              </p>
            </div>
            {entry.revertible && (
              <Button size="sm" variant="outline" onClick={() => setUndoing(entry)}>
                {t('undo')}
              </Button>
            )}
          </li>
        ))}
        {!entries?.length && (
          <li className="text-muted-foreground p-6 text-center text-sm">
            {t(entries ? 'history_none' : failure ? 'not_loaded' : 'loading')}
          </li>
        )}
      </ul>
      {entries && entries.length >= limit && limit < MOST && (
        <Button variant="outline" onClick={() => setLimit(current => Math.min(MOST, current * 2))}>
          {t('show_more')}
        </Button>
      )}
      {undoing && (
        <ConfirmDialog
          title={t('undo_title')}
          action={t('undo')}
          destructive={false}
          onConfirm={() => undo(undoing)}
          onClose={() => setUndoing(undefined)}
        >
          <p>{t('undo_help', { kind: labels.option(undoing.entity), date: when(undoing) })}</p>
        </ConfirmDialog>
      )}
    </section>
  );
}
