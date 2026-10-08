/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * Position as returned by the public API.
 *
 * Storage keeps documentary sources on every numeric position, but the public
 * response hides internal method references, which can leave a position
 * without a source. Reading a value is not evidence and the interface says so.
 */
export type PublicPosition = {
  axis_uuid: string;
  status: PublicPosition.status;
  value?: number | null;
  margin_left?: number;
  margin_right?: number;
  justification_es?: string;
  justification_en?: string;
  source_ids?: Array<string>;
};
export namespace PublicPosition {
  export enum status {
    NUMERIC = 'numeric',
    OPEN = 'open',
    NOT_APPLICABLE = 'not_applicable',
    NO_EVIDENCE = 'no_evidence',
  }
}
