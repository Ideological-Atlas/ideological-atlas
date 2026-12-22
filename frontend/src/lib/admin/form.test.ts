import { describe, expect, it } from 'vitest';
import { ADMIN_RESOURCES } from './config';
import { changedFields, formPayload, formValues, missingFields } from './form';

const { ideologies, axes } = ADMIN_RESOURCES;

describe('formulario de administración', () => {
  it('solo envía lo que se ha cambiado', () => {
    const initial = formValues(ideologies, {
      name_es: 'Liberalismo',
      tags: [{ uuid: 't1' }],
      associated_countries: [{ id: 34 }],
      wikipedia_urls: { es: 'https://es.wikipedia.org/wiki/Liberalismo' },
    });
    expect(initial.tag_uuids).toEqual(['t1']);
    expect(formPayload(ideologies, { ...initial, color: '#fff' }, initial)).toEqual({ color: '#fff' });
    expect(formPayload(ideologies, { ...initial, country_ids: [34, 44] }, initial)).toEqual({ country_ids: [34, 44] });
  });

  it('no vacía los campos que la API no ha enviado', () => {
    const initial = formValues(axes, { uuid: 'a', name: 'Economía' });
    expect(initial.name_es).toBeUndefined();
    expect(formPayload(axes, initial, initial)).toEqual({});
  });

  it('envía todo al crear y señala lo obligatorio', () => {
    const payload = formPayload(axes, { ...formValues(axes), name_es: ' ' });
    expect(Object.keys(payload)).toHaveLength(axes.fields.length);
    expect(missingFields(axes, payload, true)).toEqual(['section_uuid', 'name_es', 'left_label_es', 'right_label_es']);
    expect(missingFields(axes, { name_en: 'x' }, false)).toEqual([]);
    expect(missingFields(axes, { name_es: null }, false)).toEqual(['name_es']);
  });

  it('compara dos versiones de un registro', () => {
    expect(changedFields({ a: 1, b: [1], c: null }, { a: 1, b: [2], c: undefined, d: 'x' })).toEqual(['b', 'd']);
  });
});
