'use client';

import { useCallback, useEffect, useState, useTransition } from 'react';

import { deleteRule, saveRule } from '@/app/[locale]/admin/actions';
import { adminRequest, fetchResourceOptions, type AdminOption, type AdminRow } from '@/lib/admin/client';

type RuleRow = AdminRow & {
  uuid: string;
  kind: string;
  owner_uuid: string;
  owner_name: string | null;
  owner_context: string | null;
  conditioner_uuid: string;
  conditioner_name: string | null;
  condition_values: string[];
};

type Page = { count: number; results: RuleRow[] };

type Kind = 'axis' | 'section' | 'conditioner';

const KINDS: { value: Kind; label: string; optionsFrom: string; ownerLabel: string }[] = [
  { value: 'axis', label: 'Axis', optionsFrom: 'axes', ownerLabel: 'Visible axis' },
  { value: 'section', label: 'Section', optionsFrom: 'sections', ownerLabel: 'Visible section' },
  {
    value: 'conditioner',
    label: 'Conditioner',
    optionsFrom: 'conditioners',
    ownerLabel: 'Conditioner that becomes visible',
  },
];

const inputClassName =
  'w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground outline-none focus:border-primary';

export function RulesManager() {
  const [rows, setRows] = useState<RuleRow[]>([]);
  const [owners, setOwners] = useState<AdminOption[]>([]);
  const [conditioners, setConditioners] = useState<AdminOption[]>([]);
  const [kind, setKind] = useState<Kind>('axis');
  const [ownerUuid, setOwnerUuid] = useState('');
  const [conditionerUuid, setConditionerUuid] = useState('');
  const [conditionValues, setConditionValues] = useState('');
  const [filterKind, setFilterKind] = useState<'' | Kind>('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [isFormOpen, setIsFormOpen] = useState(false);
  const [pending, startTransition] = useTransition();

  const kindConfig = KINDS.find(entry => entry.value === kind) ?? KINDS[0];

  const loadRows = useCallback(async () => {
    try {
      const query = filterKind ? `conditions/rules/?limit=500&kind=${filterKind}` : 'conditions/rules/?limit=500';
      const page = await adminRequest<Page>(query);
      setRows(page.results);
      setError(null);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Could not load the rules');
    } finally {
      setLoading(false);
    }
  }, [filterKind]);

  const loadOptions = useCallback(async () => {
    const entries = await Promise.all(
      ['axes', 'sections', 'conditioners'].map(async key => {
        try {
          return [key, await fetchResourceOptions(key)] as const;
        } catch {
          return [key, [] as AdminOption[]] as const;
        }
      }),
    );
    const map = Object.fromEntries(entries);
    setOwners(map[kindConfig.optionsFrom] ?? []);
    setConditioners(map.conditioners ?? []);
  }, [kindConfig.optionsFrom]);

  useEffect(() => {
    void loadRows();
  }, [loadRows]);

  useEffect(() => {
    void loadOptions();
  }, [loadOptions]);

  const openCreate = () => {
    setKind('axis');
    setOwnerUuid('');
    setConditionerUuid('');
    setConditionValues('true');
    setError(null);
    setIsFormOpen(true);
  };

  const submit = () => {
    if (!ownerUuid || !conditionerUuid) {
      setError('Pick an owner and a conditioner before saving the rule');
      return;
    }

    const values = conditionValues
      .split('\n')
      .map(value => value.trim())
      .filter(Boolean);

    startTransition(async () => {
      try {
        await saveRule(kind, ownerUuid, {
          name: `Rule ${kind} ${ownerUuid.slice(0, 8)}`,
          condition_values: values,
          conditioner_uuid: conditionerUuid,
        });
        setIsFormOpen(false);
        await loadRows();
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : 'Could not save the rule');
      }
    });
  };

  const remove = (row: RuleRow) => {
    startTransition(async () => {
      try {
        await deleteRule(row.uuid, row.kind);
        await loadRows();
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : 'Could not delete the rule');
      }
    });
  };

  return (
    <section className="flex flex-col gap-4">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-foreground text-xl font-semibold">Rules</h2>
          <p className="text-muted-foreground text-sm">
            A rule hides its target until the chosen conditioner has one of the listed values.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            aria-label="Filter by target"
            className={inputClassName}
            value={filterKind}
            onChange={event => setFilterKind(event.target.value as '' | Kind)}
          >
            <option value="">All targets</option>
            {KINDS.map(entry => (
              <option key={entry.value} value={entry.value}>
                {entry.label}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={openCreate}
            className="bg-primary text-primary-foreground rounded-md px-4 py-2 text-sm font-semibold"
          >
            Add
          </button>
        </div>
      </header>

      {error ? (
        <p className="border-destructive/40 bg-destructive/10 text-destructive rounded-md border px-3 py-2 text-sm">
          {error}
        </p>
      ) : null}

      <div className="border-border overflow-x-auto rounded-lg border">
        <table className="w-full min-w-[720px] border-collapse text-sm">
          <thead className="bg-muted text-muted-foreground text-left">
            <tr>
              <th className="px-3 py-2 font-medium">Target</th>
              <th className="px-3 py-2 font-medium">Name</th>
              <th className="px-3 py-2 font-medium">Where</th>
              <th className="px-3 py-2 font-medium">Visible when</th>
              <th className="px-3 py-2 font-medium">Values</th>
              <th className="px-3 py-2 font-medium">Actions</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(row => (
              <tr key={row.uuid} className="border-border border-t">
                <td className="text-muted-foreground px-3 py-2">{row.kind}</td>
                <td className="text-foreground px-3 py-2">{row.owner_name ?? row.owner_uuid}</td>
                <td className="text-muted-foreground px-3 py-2">{row.owner_context ?? '—'}</td>
                <td className="text-muted-foreground px-3 py-2">{row.conditioner_name ?? row.conditioner_uuid}</td>
                <td className="text-muted-foreground px-3 py-2">
                  {row.condition_values?.length ? row.condition_values.join(', ') : 'true'}
                </td>
                <td className="px-3 py-2">
                  <button
                    type="button"
                    onClick={() => remove(row)}
                    className="border-destructive/50 text-destructive rounded border px-2 py-1 text-xs"
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
            {loading ? (
              <tr>
                <td className="text-muted-foreground px-3 py-6 text-center" colSpan={6}>
                  Loading…
                </td>
              </tr>
            ) : rows.length === 0 ? (
              <tr>
                <td className="text-muted-foreground px-3 py-6 text-center" colSpan={6}>
                  No rules yet.
                </td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>

      {isFormOpen ? (
        <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/50 p-4">
          <div className="border-border bg-card mt-10 w-full max-w-2xl rounded-lg border p-5">
            <h3 className="text-card-foreground mb-4 text-lg font-semibold">Create rule</h3>
            <div className="grid gap-3 md:grid-cols-2">
              <div className="flex flex-col gap-1">
                <label htmlFor="rule-kind" className="text-muted-foreground text-xs font-medium">
                  Target
                </label>
                <select
                  id="rule-kind"
                  className={inputClassName}
                  value={kind}
                  onChange={event => {
                    setKind(event.target.value as Kind);
                    setOwnerUuid('');
                  }}
                >
                  {KINDS.map(entry => (
                    <option key={entry.value} value={entry.value}>
                      {entry.label}
                    </option>
                  ))}
                </select>
              </div>
              <div className="flex flex-col gap-1">
                <label htmlFor="rule-owner" className="text-muted-foreground text-xs font-medium">
                  {kindConfig.ownerLabel}
                </label>
                <select
                  id="rule-owner"
                  className={inputClassName}
                  value={ownerUuid}
                  onChange={event => setOwnerUuid(event.target.value)}
                >
                  <option value="">—</option>
                  {owners.map(option => (
                    <option key={String(option.value)} value={String(option.value)}>
                      {option.label}
                    </option>
                  ))}
                </select>
              </div>
              <div className="flex flex-col gap-1">
                <label htmlFor="rule-conditioner" className="text-muted-foreground text-xs font-medium">
                  Visible when
                </label>
                <select
                  id="rule-conditioner"
                  className={inputClassName}
                  value={conditionerUuid}
                  onChange={event => setConditionerUuid(event.target.value)}
                >
                  <option value="">—</option>
                  {conditioners.map(option => (
                    <option key={String(option.value)} value={String(option.value)}>
                      {option.label}
                    </option>
                  ))}
                </select>
              </div>
              <div className="flex flex-col gap-1">
                <label htmlFor="rule-values" className="text-muted-foreground text-xs font-medium">
                  Accepted values (one per line, empty means true)
                </label>
                <textarea
                  id="rule-values"
                  className={`${inputClassName} h-24`}
                  value={conditionValues}
                  onChange={event => setConditionValues(event.target.value)}
                />
              </div>
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setIsFormOpen(false)}
                className="border-border text-foreground rounded-md border px-4 py-2 text-sm"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={pending}
                onClick={submit}
                className="bg-primary text-primary-foreground rounded-md px-4 py-2 text-sm font-semibold disabled:opacity-50"
              >
                {pending ? 'Saving…' : 'Save'}
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </section>
  );
}
