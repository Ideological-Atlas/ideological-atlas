import type { AdminField, AdminResource } from './config';

export type AdminRow = Record<string, unknown>;

const same = (a: unknown, b: unknown) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);

const emptyValue = (field: AdminField): unknown => {
  if (field.type === 'boolean') return false;
  if (field.type === 'multiselect' || field.type === 'stringlist') return [];
  if (field.type === 'links') return {};
  return '';
};

/** Value of a field in a stored record, or undefined when the API did not send it. */
export function storedValue(field: AdminField, row: AdminRow): unknown {
  if (field.name in row) return row[field.name] ?? emptyValue(field);
  const linked = field.linkedIn && row[field.linkedIn];
  if (Array.isArray(linked)) return (linked as AdminRow[]).map(item => item.uuid ?? item.id);
  return undefined;
}

/** What the form shows. A field the API did not send stays undefined until someone writes in it. */
export function formValues(resource: AdminResource, row?: AdminRow): AdminRow {
  return Object.fromEntries(
    resource.fields.map(field => [
      field.name,
      row ? storedValue(field, row) : (field.defaultValue ?? emptyValue(field)),
    ]),
  );
}

function clean(field: AdminField, value: unknown): unknown {
  switch (field.type) {
    case 'number':
      return value === '' || value == null ? null : Number(value);
    case 'boolean':
      return Boolean(value);
    case 'stringlist':
      return (value as string[]).map(item => item.trim()).filter(Boolean);
    case 'multiselect':
      return value;
    case 'links':
      return Object.fromEntries(Object.entries(value as Record<string, string>).filter(([, url]) => url.trim()));
    default:
      return typeof value === 'string' && !value.trim() ? null : value;
  }
}

/**
 * Body of the request: every field when creating, only the edited ones when updating. Sending an
 * untouched field could overwrite something the form never knew.
 */
export function formPayload(resource: AdminResource, values: AdminRow, initial?: AdminRow): AdminRow {
  const payload: AdminRow = {};
  for (const field of resource.fields) {
    const value = values[field.name];
    if (value === undefined) continue;
    const next = clean(field, value);
    if (initial) {
      const before = initial[field.name];
      if (before !== undefined && same(clean(field, before), next)) continue;
    }
    payload[field.name] = next;
  }
  return payload;
}

/** Names of the required fields that would be left empty. */
export function missingFields(resource: AdminResource, payload: AdminRow, creating: boolean): string[] {
  return resource.fields
    .filter(field => field.required && (creating || field.name in payload) && payload[field.name] == null)
    .map(field => field.name);
}

/** Fields that differ between two versions of a record, in order. */
export function changedFields(before: AdminRow, after: AdminRow): string[] {
  return [...new Set([...Object.keys(before), ...Object.keys(after)])].filter(name => !same(before[name], after[name]));
}
