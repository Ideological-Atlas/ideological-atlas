/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */

import type { EntityView } from './EntityView';
import type { ProfileSummary } from './ProfileSummary';
import type { RelatedEntity } from './RelatedEntity';
import type { Source } from './Source';
export type EntityDetail = {
  entity: EntityView;
  profiles: Array<ProfileSummary>;
  relations: Array<RelatedEntity>;
  sources: Array<Source>;
};
