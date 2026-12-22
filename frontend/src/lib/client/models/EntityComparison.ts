/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */

import type { EntityCard } from './EntityCard';
import type { EntityComparisonRow } from './EntityComparisonRow';
export type EntityComparison = {
  a: EntityCard;
  b: EntityCard;
  affinity: number | null;
  agreements: Array<EntityComparisonRow>;
  differences: Array<EntityComparisonRow>;
};
