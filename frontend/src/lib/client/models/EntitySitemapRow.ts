/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type EntitySitemapRow = {
  uuid: string;
  slug_es: string;
  slug_en: string;
  entity_type: EntitySitemapRow.entity_type;
};
export namespace EntitySitemapRow {
  export enum entity_type {
    PENSAMIENTO = 'pensamiento',
    MOVIMIENTO = 'movimiento',
    ORGANIZACION = 'organizacion',
    FIGURA = 'figura',
    OPINION = 'opinion',
    REGIMEN = 'regimen',
  }
}
