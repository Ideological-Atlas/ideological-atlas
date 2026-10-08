import type { IdeologyList } from './IdeologyList';

export type EntityRelationship = {
  type: string;
  direction: string;
  entity: IdeologyList;
};

export type EntityRelationships = {
  entity_uuid: string;
  relations: Array<EntityRelationship>;
};
