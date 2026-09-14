/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ConditionerRuleModel } from './ConditionerRuleModel';
export type AxisModel = {
  uuid: string;
  name: string;
  description?: string | null;
  left_label: string;
  right_label: string;
  condition_rules?: Array<ConditionerRuleModel>;
};
