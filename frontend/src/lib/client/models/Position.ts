/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type Position = {
  axis_uuid: string;
  status: Position.status;
  value?: number | null;
  margin_left?: number;
  margin_right?: number;
  justification_es: string;
  justification_en: string;
  source_ids?: Array<string>;
};
export namespace Position {
  export enum status {
    NUMERIC = 'numeric',
    OPEN = 'open',
    NOT_APPLICABLE = 'not_applicable',
    NO_EVIDENCE = 'no_evidence',
  }
}
