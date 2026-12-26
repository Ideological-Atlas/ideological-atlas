import { NextIntlClientProvider } from 'next-intl';
import { renderToStaticMarkup } from 'react-dom/server';
import { expect, it, vi } from 'vitest';
import messages from '../../../../messages/es.json';
import type { DiscoveryAffinityResponse } from '@/lib/performance-client/models/DiscoveryAffinityResponse';
import { DiscoveryList } from './DiscoveryList';

vi.mock('@/hooks/controllers/useDiscoveryController', () => ({ DISCOVERY_CATEGORIES: ['figura', 'opinion'] }));
vi.mock('@/components/molecules/DiscoveryCard', () => ({
  DiscoveryCard: ({ item }: { item: { profile_uuid: string } }) => <i>{item.profile_uuid}</i>,
}));

it('keeps opinion makers and political figures under separate headings', () => {
  const row = (profile_uuid: string) => ({ profile_uuid, scope_label: 'Economía' });
  const data = {
    categories: {},
    category_states: {},
    thematic: { figura: [row('ministra')], opinion: [row('economista')] },
  } as unknown as DiscoveryAffinityResponse;
  const html = renderToStaticMarkup(
    <NextIntlClientProvider locale="es" messages={messages}>
      <DiscoveryList data={data} />
    </NextIntlClientProvider>,
  );
  const order = ['id="thematic-figura"', '<i>ministra', 'id="thematic-opinion"', '<i>economista'];
  const at = order.map(text => html.indexOf(text));
  expect(at).not.toContain(-1);
  expect(at).toEqual([...at].sort((a, b) => a - b));
});
