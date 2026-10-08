/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */

import type { Country } from './Country';
import type { Region } from './Region';
import type { Religion } from './Religion';
import type { Tag } from './Tag';
export type IdeologyList = {
  readonly uuid: string;
  /**
   * Ideology Name
   */
  name: string;
  /**
   * Ideology Description from the point of view of a supporter
   */
  description_supporter?: string | null;
  /**
   * Ideology Description the point of view of a detractor
   */
  description_detractor?: string | null;
  /**
   * Ideology Description the point of view of a neutral
   */
  description_neutral?: string | null;
  /**
   * Ideology Flag Image
   */
  flag?: string | null;
  /**
   * Ideology Background Image
   */
  background?: string | null;
  /**
   * Ideology Color Image
   */
  color?: string | null;
  /** Connected-atlas category. */
  entity_type?: string;
  stage_label?: string | null;
  period_start?: number | null;
  period_end?: number | null;
  profile_status?: string;
  wikidata_id?: string | null;
  wikipedia_urls?: Record<string, string>;
  image_alt?: string | null;
  image_source?: string | null;
  image_credit?: string | null;
  image_license?: string | null;
  image_is_editorial?: boolean;
  /**
   * Kind of entry: doctrina, escuela, corriente, partido, movimiento, figura or régimen
   */
  tipo?: string;
  /**
   * Scope of the ideology: universal, nacional, regional or sectorial
   */
  alcance?: string;
  /**
   * Historical period: clásica, moderna, contemporánea or transhistórica
   */
  epoca?: string;
  /**
   * Whether the ideology is still alive (vigente) or historical
   */
  estado?: string;
  /**
   * Parent ideology this entry belongs to
   */
  parent_uuid?: string | null;
  readonly parent_name?: string | null;
  readonly tags: Array<Tag>;
  readonly associated_countries: Array<Country>;
  readonly associated_regions: Array<Region>;
  readonly associated_religions: Array<Religion>;
};
