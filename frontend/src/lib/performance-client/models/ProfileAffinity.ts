/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { EntityView } from './EntityView';
export type ProfileAffinity = {
  profile_uuid: string;
  entity: EntityView;
  stage_label: string;
  period_start: number | null;
  period_end: number | null;
  editorial_version: string;
  scope: ProfileAffinity.scope;
  scope_label: string;
  affinity: number | null;
  context_modifier?: number;
  comparable_axes: number;
  user_axes: number;
  minimum_axes: number;
  coverage: number;
  eligible: boolean;
  reason: string | null;
  rank?: number;
  tied?: boolean;
};
export namespace ProfileAffinity {
  export enum scope {
    GENERAL = 'general',
    THEMATIC = 'thematic',
  }
}
