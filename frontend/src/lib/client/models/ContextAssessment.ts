/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * Editorial decision for a non-axis context question.
 *
 * Context questions are deliberately separate from ``context_answers``.  The
 * latter is retained as a compatibility field for old catalogue snapshots;
 * new editorial work must record why a question is answered or unresolved.
 */
export type ContextAssessment = {
  status: ContextAssessment.status;
  answer?: string | null;
  source_ids?: Array<string>;
  justification_es?: string;
  justification_en?: string;
  model?: string;
  generated_at?: string;
};
export namespace ContextAssessment {
  export enum status {
    ANSWERED = 'answered',
    NOT_APPLICABLE = 'not_applicable',
    NO_EVIDENCE = 'no_evidence',
  }
}
