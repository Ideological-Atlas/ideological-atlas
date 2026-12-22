import type { EntityDetail } from '@/lib/client/models/EntityDetail';
import type { EntityView } from '@/lib/client/models/EntityView';

/**
 * Shapes the public pages read on the server. The slug fields are optional because an API
 * deployed before the slugs existed does not send them; the pages then keep using the uuid.
 */
export type PublicEntity = EntityView & {
  slug?: string | null;
  slugs?: { es: string; en: string } | null;
};

export type PublicEntityDetail = Omit<EntityDetail, 'entity'> & { entity: PublicEntity };

export interface PublicEntityPage {
  count: number;
  results: PublicEntity[];
}

export interface SitemapEntity {
  uuid: string;
  slug_es: string;
  slug_en: string;
  entity_type: string;
}

export interface ComparedAxis {
  axis: { uuid: string; name: string; left_label?: string | null; right_label?: string | null };
  value_a: number;
  value_b: number;
}

export interface EntityComparison {
  a: PublicEntity;
  b: PublicEntity;
  affinity: number | null;
  agreements: ComparedAxis[];
  differences: ComparedAxis[];
}
