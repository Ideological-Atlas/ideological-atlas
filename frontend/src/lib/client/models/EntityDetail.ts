/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */

import type { EntityView } from './EntityView';
import type { Profile } from './Profile';
import type { RelatedEntity } from './RelatedEntity';
import type { Source } from './Source';
export type EntityDetail = {
  entity: EntityView;
  profiles: Array<Profile>;
  relations: Array<RelatedEntity>;
  sources: Array<Source>;
};
