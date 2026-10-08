'use client';

import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { adminRequest, type AdminRow } from '@/lib/admin/client';
import { EditorialFields } from './EditorialFields';
import { EditorialCoverage } from './EditorialCoverage';

const RESOURCES = ['entities', 'profiles', 'relations', 'sources'] as const;
type Resource = (typeof RESOURCES)[number];

function blank(resource: Resource): AdminRow {
  const uuid = crypto.randomUUID().replaceAll('-', '');
  if (resource === 'sources')
    return { uuid, title: '', url: '', publisher: '', accessed: new Date().toISOString().slice(0, 10), locator: '' };
  const common = { uuid, status: 'draft', source_ids: [] };
  if (resource === 'entities')
    return {
      ...common,
      entity_type: 'pensamiento',
      name_es: '',
      name_en: '',
      description_es: '',
      description_en: '',
      aliases: [],
      traditions: [],
      topics: [],
      places: [],
      wikipedia_urls: {},
      media: null,
    };
  if (resource === 'profiles')
    return {
      ...common,
      entity_uuid: '',
      name_es: '',
      name_en: '',
      period_start: null,
      period_end: null,
      editorial_version: '1',
      scope: 'general',
      scope_axis_uuids: [],
      interpretation_es: '',
      interpretation_en: '',
      positions: [],
      context_answers: {},
    };
  return { ...common, source_uuid: '', target_uuid: '', relation_type: 'influenced_by', note_es: '', note_en: '' };
}

export function ConnectedEditor() {
  const t = useTranslations('Connected');
  const [resource, setResource] = useState<Resource>('entities');
  const [rows, setRows] = useState<AdminRow[]>([]);
  const [search, setSearch] = useState('');
  const [draft, setDraft] = useState<AdminRow>();
  const [advanced, setAdvanced] = useState('');
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  useEffect(() => {
    let active = true;
    setRows([]);
    adminRequest<{ results: AdminRow[] }>(`connected/${resource}/`)
      .then(data => {
        if (active) setRows(data.results);
      })
      .catch(e => {
        if (active) setError(String(e));
      });
    return () => {
      active = false;
    };
  }, [resource]);
  const select = (row: AdminRow) => {
    setDraft(row);
    setAdvanced(JSON.stringify(row, null, 2));
    setSaved(false);
    setError('');
  };
  const change = (name: string, value: unknown) => {
    if (!draft) return;
    let current: AdminRow;
    try {
      current = draft;
      if (advanced !== JSON.stringify(draft, null, 2)) {
        setError(t('editor_error'));
        return;
      }
    } catch {
      setError(t('editor_error'));
      return;
    }
    const next = { ...current, [name]: value };
    setDraft(next);
    setAdvanced(JSON.stringify(next, null, 2));
    setSaved(false);
  };
  const save = async () => {
    if (!draft) return;
    setSaving(true);
    setError('');
    try {
      const record = JSON.parse(advanced) as AdminRow;
      for (const name of ['aliases', 'traditions', 'topics', 'places', 'source_ids', 'scope_axis_uuids']) {
        if (Array.isArray(record[name]))
          record[name] = (record[name] as string[]).map(value => value.trim()).filter(Boolean);
      }
      const response = await adminRequest<AdminRow>(`connected/${resource}/${record.uuid}/`, {
        method: 'PUT',
        body: record,
      });
      setRows(previous => [...previous.filter(row => row.uuid !== response.uuid), response]);
      select(response);
      setSaved(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : t('editor_error'));
    } finally {
      setSaving(false);
    }
  };
  return (
    <main className="space-y-6">
      <header className="space-y-2">
        <h1 className="text-3xl font-bold">{t('editorial')}</h1>
        <p className="text-muted-foreground">{t('editorial_intro')}</p>
      </header>
      <EditorialCoverage />
      <nav className="flex flex-wrap gap-2">
        {RESOURCES.map(name => (
          <button
            key={name}
            aria-pressed={resource === name}
            onClick={() => {
              setResource(name);
              setDraft(undefined);
              setSearch('');
              setError('');
            }}
            className={`rounded-lg border px-4 py-2 ${resource === name ? 'bg-primary text-primary-foreground' : 'hover:bg-muted'}`}
          >
            {t(name === 'entities' ? 'entities' : `editor_${name}`)}
          </button>
        ))}
      </nav>
      <div className="grid gap-6 md:grid-cols-[260px_minmax(0,1fr)]">
        <aside className="space-y-3">
          <input
            className="bg-background w-full rounded-md border p-2"
            placeholder={t('search_records')}
            aria-label={t('search_records')}
            value={search}
            onChange={e => setSearch(e.target.value)}
          />
          <button className="text-primary rounded-md border px-3 py-2" onClick={() => select(blank(resource))}>
            {t('new_record')}
          </button>
          <div className="max-h-[65vh] space-y-1 overflow-y-auto">
            {rows
              .filter(row => JSON.stringify(row).toLowerCase().includes(search.toLowerCase()))
              .map(row => (
                <button
                  key={String(row.uuid)}
                  onClick={() => select(row)}
                  className={`block w-full rounded-md p-3 text-left text-sm break-words ${draft?.uuid === row.uuid ? 'bg-muted font-semibold' : 'hover:bg-muted/50'}`}
                >
                  {String(row.name_es ?? row.title ?? row.relation_type ?? row.uuid)}
                  <span className="text-muted-foreground block text-xs">{String(row.status ?? '')}</span>
                </button>
              ))}
          </div>
        </aside>
        <section className="min-w-0 space-y-4">
          {draft ? (
            <>
              {draft.status !== undefined && (
                <label className="block text-sm">
                  {t('publication')}
                  <select
                    className="bg-background ml-3 rounded-md border p-2"
                    value={String(draft.status)}
                    onChange={e => change('status', e.target.value)}
                  >
                    {['draft', 'reviewed', 'published', 'retired'].map(status => (
                      <option key={status}>{status}</option>
                    ))}
                  </select>
                </label>
              )}
              {[
                'name_es',
                'name_en',
                'entity_uuid',
                'title',
                'url',
                'publisher',
                'editorial_version',
                'period_start',
                'period_end',
              ]
                .filter(name => name in draft)
                .map(name => (
                  <label key={name} className="block text-sm">
                    {name}
                    <input
                      className="bg-background mt-1 w-full rounded-md border p-2"
                      value={String(draft[name] ?? '')}
                      onChange={e =>
                        change(
                          name,
                          name.startsWith('period_')
                            ? e.target.value
                              ? Number(e.target.value)
                              : null
                            : e.target.value,
                        )
                      }
                    />
                  </label>
                ))}
              <EditorialFields draft={draft} change={change} />
              <label className="block text-sm">
                {t('editor_json')}
                <textarea
                  aria-label={t('editor_json')}
                  spellCheck={false}
                  rows={22}
                  className="bg-background mt-2 w-full rounded-md border p-3 font-mono text-xs"
                  value={advanced}
                  onChange={e => {
                    setAdvanced(e.target.value);
                    setSaved(false);
                  }}
                />
              </label>
              <button
                disabled={saving}
                onClick={save}
                className="bg-primary text-primary-foreground rounded-lg px-5 py-3 font-semibold disabled:opacity-50"
              >
                {t(saving ? 'saving' : 'save')}
              </button>
              {saved && <p role="status">{t('saved')}</p>}
            </>
          ) : (
            <p className="text-muted-foreground">{t('editor_select')}</p>
          )}
          {error && (
            <p role="alert" className="text-destructive text-sm break-words">
              {error}
            </p>
          )}
        </section>
      </div>
    </main>
  );
}
