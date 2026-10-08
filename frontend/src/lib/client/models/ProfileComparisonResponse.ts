/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */

import type { ComparisonLevel } from './ComparisonLevel';
import type { ComparisonRow } from './ComparisonRow';
import type { ContextComparisonRow } from './ContextComparisonRow';
import type { DetailedAffinity } from './DetailedAffinity';
import type { DocumentedPosition } from './DocumentedPosition';
import type { EntityView } from './EntityView';
import type { Profile } from './Profile';
import type { Source } from './Source';
export type ProfileComparisonResponse = {
  profile: Profile;
  entity: EntityView;
  sources: Array<Source>;
  complexity_uuid: string | null;
  levels: Array<ComparisonLevel>;
  comparison: DetailedAffinity | null;
  comparison_rows: Array<ComparisonRow>;
  context_rows: Array<ContextComparisonRow>;
  documented_positions: Array<DocumentedPosition>;
};
