/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */

import type { PositionJustification } from './PositionJustification';
import type { Source } from './Source';
/**
 * Justifications of one profile section, loaded on demand by the interface.
 */
export type SectionJustifications = {
  profile_uuid: string;
  section_uuid: string;
  model?: string;
  generated_at?: string;
  items?: Record<string, PositionJustification>;
  sources?: Array<Source>;
};
