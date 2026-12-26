/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */

import type { AxisMidpointModel } from './AxisMidpointModel';
import type { ComparisonAnswer } from './ComparisonAnswer';
import type { PublicPosition } from './PublicPosition';
export type ComparisonRow = {
  axis_uuid: string;
  name: string;
  description?: string;
  left_label: string;
  right_label: string;
  midpoints?: Array<AxisMidpointModel>;
  section_uuid: string;
  section_name: string;
  section_description?: string;
  complexity_uuid: string;
  position: PublicPosition | null;
  justification: string;
  my_answer: ComparisonAnswer | null;
  affinity: number | null;
  score?: number | null;
  weight?: number | null;
  reason:
    | 'unanswered'
    | 'indifferent'
    | 'open'
    | 'not_applicable'
    | 'no_evidence'
    | 'inactive'
    | 'outside_scope'
    | null;
};
