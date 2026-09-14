/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { LevelAffinitySummary } from './LevelAffinitySummary';
export type IdeologyAffinitySummary = {
  ideology_uuid: string;
  relevant_affinity: number | null;
  total_affinity: number | null;
  complexities: Array<LevelAffinitySummary>;
};
