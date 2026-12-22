/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { EntityCard } from './EntityCard';
import type { Relation } from './Relation';
export type RelatedEntity = {
  relation: Relation;
  direction: RelatedEntity.direction;
  entity: EntityCard;
};
export namespace RelatedEntity {
  export enum direction {
    INCOMING = 'incoming',
    OUTGOING = 'outgoing',
  }
}
