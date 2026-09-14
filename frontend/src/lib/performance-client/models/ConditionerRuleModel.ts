/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ConditionerModel } from './ConditionerModel';
export type ConditionerRuleModel = {
  uuid: string;
  name: string;
  description?: string | null;
  condition_values?: Array<string> | null;
  conditioner?: ConditionerModel | null;
};
