import type { CardMedia } from '@/lib/client/models/CardMedia';

/** Anything with a picture: a card, a full entity or a result of a comparison. */
export interface MediaEntity {
  name: string;
  entity_type: string;
  color?: string | null;
  image_url?: string | null;
  image_alt?: string | null;
  media?: CardMedia | null;
}
