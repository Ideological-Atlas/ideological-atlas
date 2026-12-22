'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { Button } from '@/components/atoms/Button';
import { Modal } from '@/components/molecules/Modal';
import { ChangeList } from '@/components/organisms/admin/ChangeList';
import {
  ConfirmDialog,
  inputClass,
  PanelError,
  PanelHeader,
  useAdminErrorText,
  useAdminLabels,
} from '@/components/organisms/admin/shared';
import { adminRequest, type AdminRow } from '@/lib/admin/client';
import { blankRecord, tidyRecord, type EditorialResource } from '@/lib/admin/editorial';
import { changedFields } from '@/lib/admin/form';
import { plainText } from '@/lib/admin/search';
import { EditorialCoverage } from './EditorialCoverage';
import { EditorialFields, type ChangeField, type EditorialOptions } from './EditorialFields';
import { EditorialJson } from './EditorialJson';
import { EditorialPreview } from './EditorialPreview';

const RESOURCES = ['entities', 'profiles', 'relations', 'sources'] as const;
const LIST_LIMIT = 100;
const INPUTS = [
  'name_es',
  'name_en',
  'title',
  'url',
  'publisher',
  'editorial_version',
  'accessed',
  'period_start',
  'period_end',
];
const inputType = (name: string) =>
  name.startsWith('period_') ? 'number' : name === 'url' ? 'url' : name === 'accessed' ? 'date' : 'text';

export function ConnectedEditor() {
  const t = useTranslations('Connected');
  const tAdmin = useTranslations('Admin');
  const locale = useLocale();
  const labels = useAdminLabels();
  const errorText = useAdminErrorText();
  const [resource, setResource] = useState<EditorialResource>('entities');
  const [lists, setLists] = useState<Partial<Record<EditorialResource, AdminRow[]>>>({});
  const [failure, setFailure] = useState<unknown>();
  const [search, setSearch] = useState('');
  const [original, setOriginal] = useState<AdminRow>();
  const [draft, setDraft] = useState<AdminRow>();
  const [isNew, setIsNew] = useState(false);
  // Changes with every record shown, so the fields start again even if it is the same one.
  const [round, setRound] = useState(0);
  const [jsonBroken, setJsonBroken] = useState(false);
  const [opening, setOpening] = useState<unknown>();
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [previewing, setPreviewing] = useState(false);
  /** What was asked for while there were unsaved changes. */
  const [waiting, setWaiting] = useState<{ run: () => void }>();

  const load = useCallback((name: EditorialResource) => {
    adminRequest<{ results: AdminRow[] }>(`connected/${name}/`)
      .then(data => {
        setLists(current => ({ ...current, [name]: data.results }));
        setFailure(undefined);
      })
      .catch(setFailure);
  }, []);
  // Stages and relations point to entities, and everything points to sources.
  useEffect(() => {
    load('entities');
    load('sources');
  }, [load]);

  const entityNames = useMemo(
    () => new Map(lists.entities?.map(row => [String(row.uuid), String(row[`name_${locale}`] || row.name_es)])),
    [lists.entities, locale],
  );
  const options: EditorialOptions = useMemo(
    () => ({
      entities: [...entityNames]
        .map(([value, label]) => ({ value, label }))
        .sort((a, b) => a.label.localeCompare(b.label)),
      sources: (lists.sources ?? []).map(row => ({ value: String(row.uuid), label: String(row.title) })),
    }),
    [entityNames, lists.sources],
  );

  const title = useCallback(
    (row: AdminRow): string => {
      if (row.relation_type) {
        const [from, to] = [row.source_uuid, row.target_uuid].map(uuid => entityNames.get(String(uuid)) ?? '…');
        return `${from} · ${t(`relation_${String(row.relation_type)}_outgoing`)} · ${to}`;
      }
      return String(row.name_es || row.title || row.uuid);
    },
    [entityNames, t],
  );
  const found = useMemo(() => {
    const words = plainText(search).split(/\s+/).filter(Boolean);
    return (lists[resource] ?? [])
      .map(row => ({ row, title: title(row) }))
      .filter(({ row, title: text }) => {
        const all = plainText(`${text} ${String(row.name_en ?? '')} ${String(row.url ?? '')} ${String(row.uuid)}`);
        return words.every(word => all.includes(word));
      })
      .sort((a, b) => a.title.localeCompare(b.title));
  }, [lists, resource, search, title]);

  const record = useMemo(() => draft && tidyRecord(draft), [draft]);
  const changes = useMemo(() => (record && original ? changedFields(original, record) : []), [record, original]);
  const dirty = jsonBroken || changes.length > 0;
  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [dirty]);

  const guard = (run: () => void) => (dirty ? setWaiting({ run }) : run());
  const show = (next?: AdminRow, created = false) => {
    setOriginal(next);
    setDraft(next);
    setIsNew(created);
    setRound(current => current + 1);
    setJsonBroken(false);
    setSaved(false);
    setFailure(undefined);
  };
  /** The list of stages comes without their positions: the whole record is read before editing it. */
  const open = async (row: AdminRow) => {
    setOpening(row.uuid);
    try {
      show(await adminRequest<AdminRow>(`connected/${resource}/${String(row.uuid)}/`));
    } catch (caught) {
      setFailure(caught);
    } finally {
      setOpening(undefined);
    }
  };
  const change: ChangeField = (name, value) => {
    setSaved(false);
    setDraft(current => current && { ...current, [name]: typeof value === 'function' ? value(current[name]) : value });
  };

  const save = async () => {
    if (!record) return;
    setSaving(true);
    setFailure(undefined);
    try {
      const response = await adminRequest<AdminRow>(`connected/${resource}/${String(record.uuid)}/`, {
        method: isNew ? 'PUT' : 'PATCH',
        body: isNew ? record : Object.fromEntries(changes.map(name => [name, record[name] ?? null])),
      });
      setLists(current => ({
        ...current,
        [resource]: [...(current[resource] ?? []).filter(row => row.uuid !== response.uuid), response],
      }));
      show(response);
      setSaved(true);
    } catch (caught) {
      setFailure(caught);
    } finally {
      setPreviewing(false);
      setSaving(false);
    }
  };
  // What visitors can see is always reviewed first.
  const isPublic = resource === 'sources' || [original?.status, draft?.status].includes('published');

  return (
    <div className="space-y-6">
      <PanelHeader title={t('editorial')} description={t('editorial_intro')} />
      <EditorialCoverage />
      <nav aria-label={tAdmin('editor_kinds')} className="flex flex-wrap gap-2">
        {RESOURCES.map(name => (
          <Button
            key={name}
            variant={resource === name ? 'primary' : 'outline'}
            aria-pressed={resource === name}
            onClick={() =>
              guard(() => {
                setResource(name);
                setSearch('');
                show();
                if (!lists[name]) load(name);
              })
            }
          >
            {t(name === 'entities' ? 'entities' : `editor_${name}`)}
          </Button>
        ))}
      </nav>
      <div className="grid gap-6 md:grid-cols-[280px_minmax(0,1fr)]">
        <aside className="space-y-3">
          <input
            type="search"
            className={inputClass}
            placeholder={t('search_records')}
            aria-label={t('search_records')}
            value={search}
            onChange={event => setSearch(event.target.value)}
          />
          <Button variant="outline" onClick={() => guard(() => show(blankRecord(resource), true))}>
            {t('new_record')}
          </Button>
          <ul className="max-h-[65vh] space-y-1 overflow-y-auto">
            {found.slice(0, LIST_LIMIT).map(({ row, title: text }) => (
              <li key={String(row.uuid)}>
                <button
                  type="button"
                  aria-current={draft?.uuid === row.uuid || undefined}
                  disabled={opening !== undefined}
                  onClick={() => guard(() => void open(row))}
                  className={`block w-full rounded-md p-3 text-left text-sm break-words ${draft?.uuid === row.uuid ? 'bg-secondary font-semibold' : 'hover:bg-secondary/60'}`}
                >
                  {text}
                  {typeof row.status === 'string' && (
                    <span className="text-muted-foreground block text-xs">
                      {opening === row.uuid ? t('loading') : labels.option(row.status)}
                    </span>
                  )}
                </button>
              </li>
            ))}
          </ul>
          <p className="text-muted-foreground text-xs" aria-live="polite">
            {lists[resource]
              ? tAdmin('showing', { shown: Math.min(found.length, LIST_LIMIT), total: found.length })
              : !failure && t('loading')}
          </p>
        </aside>
        <section className="min-w-0 space-y-5">
          <PanelError onRetry={lists[resource] ? undefined : () => load(resource)}>
            {failure ? errorText(failure) : ''}
          </PanelError>
          {draft && record ? (
            <>
              {draft.status !== undefined && (
                <label className="block space-y-1 text-sm font-semibold">
                  <span>{t('publication')}</span>
                  <select
                    className={inputClass}
                    value={String(draft.status)}
                    onChange={event => change('status', event.target.value)}
                  >
                    {['draft', 'reviewed', 'published', 'retired'].map(status => (
                      <option key={status} value={status}>
                        {labels.option(status)}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              <div className="grid gap-5 sm:grid-cols-2">
                {INPUTS.filter(name => name in draft).map(name => (
                  <label key={name} className="block space-y-1 text-sm font-semibold">
                    <span>{labels.field(name)}</span>
                    <input
                      className={inputClass}
                      type={inputType(name)}
                      value={String(draft[name] ?? '')}
                      onChange={({ target }) =>
                        change(
                          name,
                          inputType(name) === 'number' ? (target.value ? Number(target.value) : null) : target.value,
                        )
                      }
                    />
                  </label>
                ))}
              </div>
              <EditorialFields key={`fields-${round}`} draft={draft} change={change} options={options} />
              <EditorialJson
                key={`json-${round}`}
                record={draft}
                onChange={next => {
                  setSaved(false);
                  setDraft({ ...next, uuid: draft.uuid });
                }}
                onBroken={setJsonBroken}
              />
              <div className="bg-card border-border sticky bottom-4 z-10 flex flex-wrap items-center gap-3 rounded-xl border p-4 shadow-lg">
                <Button
                  isLoading={saving}
                  disabled={jsonBroken || !dirty}
                  onClick={() => (isPublic ? setPreviewing(true) : void save())}
                >
                  {isPublic ? tAdmin('review_changes') : t('save')}
                </Button>
                <Button variant="outline" disabled={jsonBroken} onClick={() => setPreviewing(true)}>
                  {tAdmin('preview')}
                </Button>
                <p role="status" className="text-muted-foreground text-sm">
                  {jsonBroken
                    ? tAdmin('json_invalid')
                    : dirty
                      ? tAdmin('unsaved', { count: changes.length })
                      : saved && t('saved')}
                </p>
              </div>
            </>
          ) : (
            <p className="text-muted-foreground">{t('editor_select')}</p>
          )}
        </section>
      </div>
      <Modal
        isOpen={previewing && !!record}
        onClose={() => setPreviewing(false)}
        maxWidth="max-w-4xl"
        title={tAdmin('preview_title')}
      >
        {record && original && (
          <div className="space-y-8 p-6">
            <EditorialPreview record={record} title={title(record)} />
            {!isNew && (
              <section className="space-y-3">
                <h3 className="font-bold">{tAdmin('changes')}</h3>
                <ChangeList
                  names={changes}
                  before={original}
                  after={record}
                  format={(name, value) =>
                    name === 'status'
                      ? labels.option(String(value))
                      : name.endsWith('_uuid')
                        ? entityNames.get(String(value))
                        : undefined
                  }
                />
              </section>
            )}
            <div className="flex flex-wrap justify-end gap-3">
              <Button variant="ghost" onClick={() => setPreviewing(false)}>
                {tAdmin('keep_editing')}
              </Button>
              <Button isLoading={saving} disabled={!dirty} onClick={() => void save()}>
                {tAdmin(record.status === 'published' && original.status !== 'published' ? 'publish' : 'save_now')}
              </Button>
            </div>
          </div>
        )}
      </Modal>
      {waiting && (
        <ConfirmDialog
          title={tAdmin('discard_title')}
          action={tAdmin('discard')}
          onConfirm={waiting.run}
          onClose={() => setWaiting(undefined)}
        >
          <p>{tAdmin('discard_help')}</p>
        </ConfirmDialog>
      )}
    </div>
  );
}
