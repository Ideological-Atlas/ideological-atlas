/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ContextAssessment } from './ContextAssessment';
import type { Media } from './Media';
import type { Position } from './Position';
export type Profile = {
  uuid: string;
  entity_uuid: string;
  name_es: string;
  name_en: string;
  period_start?: number | null;
  period_end?: number | null;
  editorial_version: string;
  status?: Profile.status;
  scope?: Profile.scope;
  scope_axis_uuids?: Array<string>;
  scope_label_es?: string;
  scope_label_en?: string;
  interpretation_es: string;
  interpretation_en: string;
  source_ids?: Array<string>;
  media?: Media | null;
  positions?: Array<Position>;
  context_answers?: Record<string, string>;
  context_assessments?: Record<string, ContextAssessment>;
};
export namespace Profile {
  export enum status {
    DRAFT = 'draft',
    REVIEWED = 'reviewed',
    PUBLISHED = 'published',
    RETIRED = 'retired',
  }
  export enum scope {
    GENERAL = 'general',
    THEMATIC = 'thematic',
  }
}
