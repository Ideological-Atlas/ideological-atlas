import { readFileSync } from 'node:fs';
import { expect, it } from 'vitest';
import { axisSides } from './axis-sides';

const labels = { left_label: 'Ley: antigua', right_label: 'Ley civil' };

it('explains each end from its own line', () => {
  const description = 'Ley: antigua: La de siempre.\nLey civil: La misma para todos.';
  expect(axisSides({ ...labels, description })).toEqual({ left: 'La de siempre.', right: 'La misma para todos.' });
});

it('explains nothing when the description does not name its ends', () => {
  expect(axisSides({ ...labels, description: 'Esta pregunta contrasta «Ley: antigua» y «Ley civil».' })).toEqual({});
  expect(axisSides({ ...labels, description: null })).toEqual({});
});

it('reads both languages of the described questions', () => {
  const rows = JSON.parse(readFileSync('../content/fixtures/03_axes.json', 'utf8')) as {
    fields: Record<string, string>;
  }[];
  const described = rows.filter(({ fields }) => fields.description_es?.startsWith(`${fields.left_label_es}: `));
  expect(described.length).toBeGreaterThanOrEqual(13);
  for (const { fields } of described) {
    for (const language of ['es', 'en']) {
      const { left, right } = axisSides({
        description: fields[`description_${language}`],
        left_label: fields[`left_label_${language}`],
        right_label: fields[`right_label_${language}`],
      });
      expect(left, fields.name_es).toBeTruthy();
      expect(right, fields.name_es).toBeTruthy();
    }
  }
});
