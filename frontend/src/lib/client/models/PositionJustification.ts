/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * One detailed justification for a single axis, in both languages.
 */
export type PositionJustification = {
  es?: string;
  en?: string;
  source_ids?: Array<string>;
  status?: PositionJustification.status;
};
export namespace PositionJustification {
  export enum status {
    OK = 'ok',
    PARTIAL = 'partial',
    FALLBACK = 'fallback',
  }
}
