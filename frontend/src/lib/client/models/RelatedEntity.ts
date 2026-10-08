/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { EntityView } from './EntityView';
import type { Relation } from './Relation';
export type RelatedEntity = {
  relation: Relation;
  direction: RelatedEntity.direction;
  entity: EntityView;
};
export namespace RelatedEntity {
  export enum direction {
    INCOMING = 'incoming',
    OUTGOING = 'outgoing',
  }
}
