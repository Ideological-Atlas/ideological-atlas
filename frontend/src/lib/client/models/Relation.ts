/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type Relation = {
  uuid: string;
  source_uuid: string;
  target_uuid: string;
  relation_type: Relation.relation_type;
  source_ids: Array<string>;
  note_es?: string;
  note_en?: string;
  status?: Relation.status;
};
export namespace Relation {
  export enum relation_type {
    CURRENT_OF = 'current_of',
    INFLUENCED_BY = 'influenced_by',
    LED_BY = 'led_by',
    ADVOCATED_BY = 'advocated_by',
    MEMBER_OF = 'member_of',
    GOVERNED_BY = 'governed_by',
  }
  export enum status {
    DRAFT = 'draft',
    REVIEWED = 'reviewed',
    PUBLISHED = 'published',
    RETIRED = 'retired',
  }
}
