/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { CompletedAnswerRequest } from './CompletedAnswerRequest';
export type AffinityBatchRequest = {
  ideology_uuids: Array<string>;
  source_answer_uuid?: string | null;
  answers?: CompletedAnswerRequest | null;
};
