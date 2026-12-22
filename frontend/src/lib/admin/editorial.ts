import type { AdminRow } from './form';

export type EditorialResource = 'entities' | 'profiles' | 'relations' | 'sources';

const TEXT_LISTS = ['aliases', 'traditions', 'topics', 'places', 'source_ids', 'scope_axis_uuids'];

/** A new record with every field its form edits. */
export function blankRecord(resource: EditorialResource): AdminRow {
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

/** Lists are edited one value per line: drop the blank ones. */
export const tidyRecord = (record: AdminRow): AdminRow =>
  Object.fromEntries(
    Object.entries(record).map(([name, value]) => [
      name,
      TEXT_LISTS.includes(name) && Array.isArray(value)
        ? value.map(item => String(item).trim()).filter(Boolean)
        : value,
    ]),
  );
