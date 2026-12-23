'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';
import { toast } from 'sonner';
import { Button } from '@/components/atoms/Button';
import { Modal } from '@/components/molecules/Modal';
import { adminRequest, fetchAll, type AdminRow } from '@/lib/admin/client';
import { possibleValues, RULE_KINDS, ruleRequest, type RuleDraft, type RuleKind } from '@/lib/admin/rules';
import { plainText } from '@/lib/admin/search';
import { cn } from '@/lib/utils';
import { ConfirmDialog, inputClass, PanelError, PanelHeader, useAdminErrorText, useAdminLabels } from './shared';

type RuleRow = {
  uuid: string;
  kind: RuleKind;
  owner_uuid: string;
  owner_name: string | null;
  owner_context: string | null;
  conditioner_uuid: string;
  conditioner_name: string | null;
  condition_values: string[];
};
type Options = Record<'axes' | 'sections' | 'conditioners', AdminRow[]>;

const PAGE = 50;
const rulePath = (row: RuleRow) => `conditions/rules/${row.uuid}/?kind=${row.kind}`;
const byName = (a: AdminRow, b: AdminRow) => String(a.name).localeCompare(String(b.name));

function RuleForm({ row, onClose, onSaved }: { row?: RuleRow; onClose: () => void; onSaved: () => void }) {
  const t = useTranslations('Admin');
  const tCommon = useTranslations('Common');
  const atlas = useTranslations('Atlas');
  const labels = useAdminLabels();
  const errorText = useAdminErrorText();
  const [draft, setDraft] = useState<RuleDraft>({
    kind: row?.kind ?? 'axis',
    target: row?.owner_uuid ?? '',
    trigger: row?.conditioner_uuid ?? '',
    values: row?.condition_values ?? [],
  });
  const [options, setOptions] = useState<Options>();
  const [failure, setFailure] = useState<unknown>();
  const [incomplete, setIncomplete] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    Promise.all([fetchAll('axes/'), fetchAll('sections/'), fetchAll('conditioners/')])
      .then(([axes, sections, conditioners]) => {
        if (active) setOptions({ axes, sections, conditioners });
      })
      .catch(caught => {
        if (active) setFailure(caught);
      });
    return () => {
      active = false;
    };
  }, []);

  const targets = options?.[RULE_KINDS.find(kind => kind.value === draft.kind)!.resource] ?? [];
  const accepted = possibleValues(
    options?.conditioners.find(item => item.uuid === draft.trigger),
    atlas('indifferent_status'),
  );
  const change = (part: Partial<RuleDraft>) => setDraft(current => ({ ...current, ...part }));

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    const values = draft.values.map(value => value.trim()).filter(Boolean);
    if (!draft.target || !draft.trigger || !values.length || draft.target === draft.trigger) {
      setIncomplete(true);
      return;
    }
    setBusy(true);
    setFailure(undefined);
    try {
      const { path, body } = ruleRequest({ ...draft, values });
      await adminRequest(path, { method: 'POST', body });
      // There is no edit in the API: the new rule goes in first, so nothing is lost if this fails.
      if (row) await adminRequest(rulePath(row), { method: 'DELETE' });
      onSaved();
    } catch (caught) {
      setFailure(caught);
      setBusy(false);
    }
  };

  const picker = (id: 'target' | 'trigger', label: string, list: AdminRow[]) => (
    <label className="block space-y-1 text-sm font-semibold">
      <span>{label}</span>
      <select
        className={inputClass}
        value={draft[id]}
        disabled={!options}
        onChange={event =>
          change(id === 'trigger' ? { trigger: event.target.value, values: [] } : { target: event.target.value })
        }
      >
        <option value="">{options ? '—' : t('loading')}</option>
        {list.toSorted(byName).map(item => (
          <option key={String(item.uuid)} value={String(item.uuid)}>
            {String(item.name)}
          </option>
        ))}
      </select>
    </label>
  );

  return (
    <Modal isOpen onClose={onClose} maxWidth="max-w-2xl" title={t(row ? 'rule_edit' : 'rule_new')}>
      <form onSubmit={save} className="space-y-5 p-6">
        <PanelError>{failure ? errorText(failure) : incomplete ? t('rule_incomplete') : ''}</PanelError>
        <div className="grid gap-5 md:grid-cols-2">
          <label className="block space-y-1 text-sm font-semibold">
            <span>{t('rule_kind')}</span>
            <select
              className={inputClass}
              value={draft.kind}
              onChange={event => change({ kind: event.target.value as RuleKind, target: '' })}
            >
              {RULE_KINDS.map(kind => (
                <option key={kind.value} value={kind.value}>
                  {labels.option(kind.value)}
                </option>
              ))}
            </select>
          </label>
          {picker('target', t('rule_target'), targets)}
          {picker('trigger', t('rule_trigger'), options?.conditioners ?? [])}
          <fieldset className="space-y-1 text-sm">
            <legend className="font-semibold">{t('rule_values')}</legend>
            {accepted ? (
              <ul className="border-border max-h-48 overflow-y-auto rounded-md border p-2">
                {accepted.map(value => (
                  <li key={value}>
                    <label className="flex items-center gap-2 py-1">
                      <input
                        type="checkbox"
                        className="accent-primary"
                        checked={draft.values.includes(value)}
                        onChange={event =>
                          change({
                            values: event.target.checked
                              ? [...draft.values, value]
                              : draft.values.filter(item => item !== value),
                          })
                        }
                      />
                      {labels.option(value)}
                    </label>
                  </li>
                ))}
              </ul>
            ) : (
              <>
                <textarea
                  rows={4}
                  className={inputClass}
                  aria-label={t('rule_values')}
                  disabled={!draft.trigger}
                  value={draft.values.join('\n')}
                  onChange={event => change({ values: event.target.value.split('\n') })}
                />
                <p className="text-muted-foreground text-xs">{t('one_per_line')}</p>
              </>
            )}
          </fieldset>
        </div>
        <div className="flex flex-wrap justify-end gap-3">
          <Button type="button" variant="ghost" onClick={onClose}>
            {tCommon('cancel')}
          </Button>
          <Button type="submit" isLoading={busy} disabled={!options}>
            {t('save_now')}
          </Button>
        </div>
      </form>
    </Modal>
  );
}

export function RulesManager() {
  const t = useTranslations('Admin');
  const labels = useAdminLabels();
  const errorText = useAdminErrorText();
  const [rows, setRows] = useState<RuleRow[]>();
  const [failure, setFailure] = useState<unknown>();
  const [version, setVersion] = useState(0);
  const [kind, setKind] = useState<'' | RuleKind>('');
  const [search, setSearch] = useState('');
  const [shown, setShown] = useState(PAGE);
  const [editing, setEditing] = useState<{ row?: RuleRow }>();
  const [deleting, setDeleting] = useState<RuleRow>();

  useEffect(() => {
    let active = true;
    fetchAll<RuleRow>('conditions/rules/')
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
  }, [version]);

  const reload = useCallback(() => setVersion(current => current + 1), []);
  const found = useMemo(() => {
    const text = plainText(search.trim());
    return (rows ?? []).filter(
      row =>
        (!kind || row.kind === kind) &&
        plainText(`${row.owner_name} ${row.owner_context} ${row.conditioner_name}`).includes(text),
    );
  }, [rows, kind, search]);
  const name = (row: RuleRow) => row.owner_name ?? row.owner_uuid;
  const done = (message: string) => {
    setEditing(undefined);
    toast.success(message);
    reload();
  };

  return (
    <section className="space-y-6">
      <PanelHeader title={t('resources.rules')} description={t('resources_help.rules')}>
        <Button onClick={() => setEditing({})}>{t('add')}</Button>
      </PanelHeader>
      <div className="flex flex-wrap gap-3">
        <input
          type="search"
          className={`${inputClass} max-w-md`}
          placeholder={t('search')}
          aria-label={t('search')}
          value={search}
          onChange={event => setSearch(event.target.value)}
        />
        <select
          className={cn(inputClass, 'w-auto')}
          aria-label={t('rule_kind')}
          value={kind}
          onChange={event => setKind(event.target.value as '' | RuleKind)}
        >
          <option value="">{t('rule_all')}</option>
          {RULE_KINDS.map(item => (
            <option key={item.value} value={item.value}>
              {labels.option(item.value)}
            </option>
          ))}
        </select>
      </div>
      <PanelError onRetry={reload}>{failure ? errorText(failure) : ''}</PanelError>
      <div className="border-border overflow-x-auto rounded-lg border">
        <table className="w-full min-w-[760px] text-left text-sm">
          <thead className="bg-secondary text-muted-foreground">
            <tr>
              {['rule_target', 'rule_trigger', 'rule_values', 'actions'].map(column => (
                <th key={column} scope="col" className="px-4 py-3 font-semibold">
                  {t(column)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-border divide-y">
            {found.slice(0, shown).map(row => (
              <tr key={`${row.kind}-${row.uuid}`}>
                <td className="px-4 py-3">
                  <p className="font-semibold">{name(row)}</p>
                  <p className="text-muted-foreground text-xs">
                    {[labels.option(row.kind), row.owner_context].filter(Boolean).join(' · ')}
                  </p>
                </td>
                <td className="text-muted-foreground px-4 py-3">{row.conditioner_name ?? row.conditioner_uuid}</td>
                <td className="text-muted-foreground px-4 py-3">
                  {(row.condition_values.length ? row.condition_values : ['true']).map(labels.option).join(', ')}
                </td>
                <td className="px-4 py-3">
                  <div className="flex gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => setEditing({ row })}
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
      {found.length > shown && (
        <Button variant="outline" onClick={() => setShown(current => current + PAGE)}>
          {t('show_more')}
        </Button>
      )}
      {editing && <RuleForm row={editing.row} onClose={() => setEditing(undefined)} onSaved={() => done(t('saved'))} />}
      {deleting && (
        <ConfirmDialog
          title={t('rule_delete_title')}
          action={t('delete')}
          onConfirm={async () => {
            await adminRequest(rulePath(deleting), { method: 'DELETE' });
            done(t('deleted'));
          }}
          onClose={() => setDeleting(undefined)}
        >
          <p>{t('rule_delete_help', { name: name(deleting) })}</p>
        </ConfirmDialog>
      )}
    </section>
  );
}
