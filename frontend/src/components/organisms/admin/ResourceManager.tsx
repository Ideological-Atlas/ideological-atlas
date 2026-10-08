'use client';

import { useCallback, useEffect, useMemo, useState, useTransition } from 'react';

import { deleteResource, saveResource } from '@/app/[locale]/admin/actions';
import type { AdminField, AdminResource } from '@/lib/admin/config';
import { fetchResourceOptions, fetchResourceRows, type AdminOption } from '@/lib/admin/client';

type Props = {
  resource: AdminResource;
  conditionerTypes: AdminOption[];
};

const inputClassName =
  'w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground outline-none focus:border-primary';

function initialValues(resource: AdminResource, row?: Record<string, unknown>) {
  const values: Record<string, unknown> = {};
  for (const field of resource.fields) {
    const current = row?.[field.name];
    if (current !== undefined && current !== null) {
      values[field.name] =
        field.name === 'wikipedia_urls' && typeof current === 'object' ? JSON.stringify(current, null, 2) : current;
    } else if (field.type === 'boolean') {
      values[field.name] = field.defaultValue ?? false;
    } else if (field.type === 'multiselect') {
      values[field.name] = [];
    } else {
      values[field.name] = field.defaultValue ?? '';
    }
  }
  return values;
}

function buildPayload(resource: AdminResource, values: Record<string, unknown>) {
  const payload: Record<string, unknown> = {};

  for (const field of resource.fields) {
    if (field.readOnly) continue;
    const raw = values[field.name];

    switch (field.type) {
      case 'number':
        payload[field.name] = raw === '' || raw === null || raw === undefined ? null : Number(raw);
        break;
      case 'boolean':
        payload[field.name] = Boolean(raw);
        break;
      case 'multiselect':
        payload[field.name] = Array.isArray(raw) ? raw : [];
        break;
      case 'stringlist':
        payload[field.name] = String(raw ?? '')
          .split('\n')
          .map(item => item.trim())
          .filter(Boolean);
        break;
      default:
        if (field.name === 'wikipedia_urls') {
          try {
            const parsed = JSON.parse(String(raw ?? '{}'));
            payload[field.name] = parsed && typeof parsed === 'object' && !Array.isArray(parsed) ? parsed : {};
          } catch {
            payload[field.name] = {};
          }
        } else {
          payload[field.name] = raw === '' ? null : raw;
        }
    }
  }

  return payload;
}

export function ResourceManager({ resource, conditionerTypes }: Props) {
  const [editing, setEditing] = useState<Record<string, unknown> | null>(null);
  const [values, setValues] = useState<Record<string, unknown>>(() => initialValues(resource));
  const [error, setError] = useState<string | null>(null);
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [options, setOptions] = useState<Record<string, AdminOption[]>>({});
  const [loading, setLoading] = useState(true);
  const [pending, startTransition] = useTransition();

  const typeOptions = useMemo(() => conditionerTypes, [conditionerTypes]);

  const loadRows = useCallback(async () => {
    try {
      const page = await fetchResourceRows(resource.key);
      setRows(page.results);
      setError(null);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Could not load the records');
    } finally {
      setLoading(false);
    }
  }, [resource.key]);

  useEffect(() => {
    void loadRows();
  }, [loadRows]);

  const loadOptions = useCallback(async () => {
    const keys = new Set<string>();
    for (const field of resource.fields) {
      if (field.optionsFrom) {
        keys.add(field.optionsFrom);
      }
    }

    const entries = await Promise.all(
      Array.from(keys).map(async key => {
        try {
          return [key, await fetchResourceOptions(key)] as const;
        } catch {
          return [key, [] as AdminOption[]] as const;
        }
      }),
    );

    setOptions(Object.fromEntries(entries));
  }, [resource.fields]);

  const openCreate = () => {
    setEditing({});
    setValues(initialValues(resource));
    setError(null);
    void loadOptions();
  };

  const openEdit = (row: Record<string, unknown>) => {
    setEditing(row);
    setValues(initialValues(resource, row));
    setError(null);
    void loadOptions();
  };

  const close = () => {
    setEditing(null);
    setError(null);
  };

  const submit = () => {
    const payload = buildPayload(resource, values);
    const current = editing ?? {};
    const id = current[resource.idField];

    startTransition(async () => {
      try {
        await saveResource(resource.key, resource.idField, id, payload);
        close();
        await loadRows();
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : 'Could not save');
      }
    });
  };

  const remove = (row: Record<string, unknown>) => {
    const id = row[resource.idField];
    startTransition(async () => {
      try {
        await deleteResource(resource.key, id);
        await loadRows();
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : 'Could not delete');
      }
    });
  };

  const renderInput = (field: AdminField) => {
    const value = values[field.name];
    const inputId = `admin-field-${field.name}`;
    const fieldOptions =
      field.options ??
      (field.name === 'type' ? typeOptions : field.optionsFrom ? (options[field.optionsFrom] ?? []) : []);

    if (field.type === 'boolean') {
      return (
        <label className="text-foreground flex items-center gap-2 text-sm">
          <input
            id={inputId}
            type="checkbox"
            checked={Boolean(value)}
            onChange={event => setValues(current => ({ ...current, [field.name]: event.target.checked }))}
          />
          {field.label}
        </label>
      );
    }

    if (field.type === 'select') {
      return (
        <select
          id={inputId}
          className={inputClassName}
          value={String(value ?? '')}
          onChange={event => setValues(current => ({ ...current, [field.name]: event.target.value }))}
        >
          <option value="">—</option>
          {fieldOptions.map(option => (
            <option key={String(option.value)} value={String(option.value)}>
              {option.label}
            </option>
          ))}
        </select>
      );
    }

    if (field.type === 'multiselect') {
      const selected = Array.isArray(value) ? value.map(String) : [];
      return (
        <select
          id={inputId}
          multiple
          className={`${inputClassName} h-32`}
          value={selected}
          onChange={event =>
            setValues(current => ({
              ...current,
              [field.name]: Array.from(event.target.selectedOptions).map(option => {
                const numeric = fieldOptions.find(entry => String(entry.value) === option.value);
                return numeric && typeof numeric.value === 'number' ? numeric.value : option.value;
              }),
            }))
          }
        >
          {fieldOptions.map(option => (
            <option key={String(option.value)} value={String(option.value)}>
              {option.label}
            </option>
          ))}
        </select>
      );
    }

    if (field.type === 'textarea' || field.type === 'stringlist') {
      const text = Array.isArray(value) ? value.join('\n') : String(value ?? '');
      return (
        <textarea
          id={inputId}
          className={`${inputClassName} h-24`}
          value={text}
          onChange={event => setValues(current => ({ ...current, [field.name]: event.target.value }))}
        />
      );
    }

    return (
      <input
        id={inputId}
        className={inputClassName}
        type={field.type === 'number' ? 'number' : 'text'}
        value={String(value ?? '')}
        readOnly={field.readOnly}
        onChange={event => setValues(current => ({ ...current, [field.name]: event.target.value }))}
      />
    );
  };

  return (
    <section className="flex flex-col gap-4">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-foreground text-xl font-semibold">{resource.label}</h2>
          <p className="text-muted-foreground text-sm">{resource.description}</p>
        </div>
        <button
          type="button"
          onClick={openCreate}
          className="bg-primary text-primary-foreground rounded-md px-4 py-2 text-sm font-semibold"
        >
          Add
        </button>
      </header>

      {error ? (
        <p className="border-destructive/40 bg-destructive/10 text-destructive rounded-md border px-3 py-2 text-sm">
          {error}
        </p>
      ) : null}

      <div className="border-border overflow-x-auto rounded-lg border">
        <table className="w-full min-w-[640px] border-collapse text-sm">
          <thead className="bg-muted text-muted-foreground text-left">
            <tr>
              <th className="px-3 py-2 font-medium">Name</th>
              {resource.fields
                .filter(field => !['name_es', 'name'].includes(field.name))
                .slice(0, 4)
                .map(field => (
                  <th key={field.name} className="px-3 py-2 font-medium">
                    {field.label}
                  </th>
                ))}
              <th className="px-3 py-2 font-medium">Actions</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(row => (
              <tr key={String(row[resource.idField])} className="border-border border-t">
                <td className="text-foreground px-3 py-2">
                  {String(row[resource.titleField] ?? row[resource.idField] ?? '')}
                </td>
                {resource.fields
                  .filter(field => !['name_es', 'name'].includes(field.name))
                  .slice(0, 4)
                  .map(field => (
                    <td key={field.name} className="text-muted-foreground px-3 py-2">
                      {Array.isArray(row[field.name])
                        ? (row[field.name] as unknown[]).length
                        : typeof row[field.name] === 'boolean'
                          ? row[field.name]
                            ? 'Yes'
                            : 'No'
                          : String(row[field.name] ?? '—').slice(0, 60)}
                    </td>
                  ))}
                <td className="flex gap-2 px-3 py-2">
                  <button
                    type="button"
                    onClick={() => openEdit(row)}
                    className="border-border text-foreground rounded border px-2 py-1 text-xs"
                  >
                    Edit
                  </button>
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
                  No records yet.
                </td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>

      {editing ? (
        <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/50 p-4">
          <div className="border-border bg-card mt-10 w-full max-w-2xl rounded-lg border p-5">
            <h3 className="text-card-foreground mb-4 text-lg font-semibold">
              {editing[resource.idField] ? 'Edit' : 'Create'} {resource.label.slice(0, -1)}
            </h3>
            <div className="grid gap-3 md:grid-cols-2">
              {resource.fields.map(field => (
                <div key={field.name} className="flex flex-col gap-1">
                  {field.type !== 'boolean' ? (
                    <label htmlFor={`admin-field-${field.name}`} className="text-muted-foreground text-xs font-medium">
                      {field.label}
                      {field.required ? ' *' : ''}
                    </label>
                  ) : null}
                  {renderInput(field)}
                </div>
              ))}
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={close}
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
