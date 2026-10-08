/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ConditionerModel } from './ConditionerModel';
export type ContextComparisonRow = {
  conditioner: ConditionerModel;
  target_answer: string;
  target_status?: ContextComparisonRow.target_status;
  target_source_ids?: Array<string>;
  target_justification?: string;
  my_answer?: string | null;
  match?: boolean | null;
  affinity?: number | null;
};
export namespace ContextComparisonRow {
  export enum target_status {
    ANSWERED = 'answered',
    NOT_APPLICABLE = 'not_applicable',
    NO_EVIDENCE = 'no_evidence',
  }
}
