/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { CardMedia } from './CardMedia';
export type EntityCard = {
  uuid: string;
  slug: string;
  name: string;
  description: string;
  entity_type: EntityCard.entity_type;
  image_url?: string | null;
  image_alt?: string | null;
  color?: string | null;
  period_start?: number | null;
  period_end?: number | null;
  media?: CardMedia | null;
  published_profile_uuids?: Array<string> | null;
};
export namespace EntityCard {
  export enum entity_type {
    PENSAMIENTO = 'pensamiento',
    MOVIMIENTO = 'movimiento',
    ORGANIZACION = 'organizacion',
    FIGURA = 'figura',
    OPINION = 'opinion',
    REGIMEN = 'regimen',
  }
}
