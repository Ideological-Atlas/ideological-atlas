/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * Stage of an entity without its positions, which `/api/profiles/{uuid}/` returns.
 */
export type ProfileSummary = {
  uuid: string;
  entity_uuid: string;
  name_es: string;
  name_en: string;
  period_start?: number | null;
  period_end?: number | null;
  editorial_version?: string;
  scope?: ProfileSummary.scope;
  scope_label_es?: string;
  scope_label_en?: string;
  interpretation_es?: string;
  interpretation_en?: string;
};
export namespace ProfileSummary {
  export enum scope {
    GENERAL = 'general',
    THEMATIC = 'thematic',
  }
}
