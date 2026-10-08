/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ComparedPosition } from './ComparedPosition';
import type { EntityView } from './EntityView';
import type { ExcludedPosition } from './ExcludedPosition';
export type DetailedAffinity = {
  profile_uuid: string;
  entity: EntityView;
  stage_label: string;
  period_start: number | null;
  period_end: number | null;
  editorial_version: string;
  scope: DetailedAffinity.scope;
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
  axes: Array<ComparedPosition>;
  exclusions: Array<ExcludedPosition>;
};
export namespace DetailedAffinity {
  export enum scope {
    GENERAL = 'general',
    THEMATIC = 'thematic',
  }
}
