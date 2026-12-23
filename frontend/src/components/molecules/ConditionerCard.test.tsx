import { NextIntlClientProvider } from 'next-intl';
import { renderToStaticMarkup } from 'react-dom/server';
import { expect, it } from 'vitest';
import messages from '../../../messages/es.json';
import { ConditionerCard } from './ConditionerCard';
import { TypeEnum } from '@/lib/client/models/TypeEnum';
import type { IdeologyConditioner } from '@/lib/client/models/IdeologyConditioner';

const card = (question: Partial<IdeologyConditioner> & { multiple?: boolean }, props: object) =>
  renderToStaticMarkup(
    <NextIntlClientProvider locale="es" messages={messages}>
      <ConditionerCard
        conditioner={{ uuid: 'q', name: 'Pregunta', source_axis_uuid: null, ...question } as IdeologyConditioner}
        dependencyNames={[]}
        {...props}
      />
    </NextIntlClientProvider>,
  );
const structure = { type: TypeEnum.CATEGORICAL, accepted_values: ['Federal', 'Confederal'] };

it('lets any context question be marked as indifferent', () => {
  const editable = { onSave: () => {} };
  for (const question of [structure, { type: TypeEnum.BOOLEAN }]) {
    expect(card(question, editable)).toContain('role="checkbox" aria-checked="false"');
    expect(card(question, { ...editable, answer: 'Indiferente' })).toContain('role="checkbox" aria-checked="true"');
  }
  expect(card(structure, { ...editable, answer: 'Indifferent' })).toContain('Seleccionar');
  expect(card({ type: TypeEnum.BOOLEAN }, { ...editable, answer: 'Indiferente' })).not.toContain('aria-pressed="true"');
});

it('does not read the indifference of somebody else as a no', () => {
  const html = card(
    { type: TypeEnum.BOOLEAN },
    { onSave: () => {}, variant: 'other', otherAnswer: 'Indifferent', targetUsername: 'ana' },
  );
  expect(html).toMatch(/@ana:<\/span><span[^>]*>Indiferente</);
});

it('shows every option of a question that takes several', () => {
  const languages = { type: TypeEnum.CATEGORICAL, accepted_values: ['Inglés', 'Francés', 'Chino'], multiple: true };
  const html = card(languages, {
    onSave: () => {},
    answer: 'Inglés|Chino',
    variant: 'other',
    otherAnswer: 'Francés|Chino',
  });
  expect(html.match(/aria-pressed="true"[^>]*>[^<]+/g)?.map(text => text.split('>')[1])).toEqual(['Inglés', 'Chino']);
  expect(html).toContain('Puedes elegir varias');
  expect(html).toContain('Francés, Chino');
});
