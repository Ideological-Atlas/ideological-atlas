/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { EntitySlugs } from './EntitySlugs';
import type { Media } from './Media';
export type EntityView = {
  uuid: string;
  entity_type: EntityView.entity_type;
  name_es: string;
  name_en: string;
  aliases?: Array<string>;
  description_es: string;
  description_en: string;
  description_neutral_es?: string;
  description_neutral_en?: string;
  description_supporter_es?: string;
  description_supporter_en?: string;
  description_detractor_es?: string;
  description_detractor_en?: string;
  perspectives_source_uuid?: string | null;
  traditions?: Array<string>;
  topics?: Array<string>;
  places?: Array<string>;
  period_start?: number | null;
  period_end?: number | null;
  color?: string;
  status?: EntityView.status;
  wikidata_id?: string | null;
  wikipedia_urls?: Record<string, string>;
  wikipedia_checked?: string | null;
  media?: Media | null;
  source_ids?: Array<string>;
  editorial_note?: string;
  redirect_uuid?: string | null;
  former_slugs?: Array<string>;
  slug: string;
  slugs: EntitySlugs;
  name: string;
  description: string;
  image_url?: string | null;
  image_alt?: string | null;
  published_profile_uuids?: Array<string> | null;
};
export namespace EntityView {
  export enum entity_type {
    PENSAMIENTO = 'pensamiento',
    MOVIMIENTO = 'movimiento',
    ORGANIZACION = 'organizacion',
    FIGURA = 'figura',
    OPINION = 'opinion',
    REGIMEN = 'regimen',
  }
  export enum status {
    DRAFT = 'draft',
    REVIEWED = 'reviewed',
    PUBLISHED = 'published',
    RETIRED = 'retired',
  }
}
