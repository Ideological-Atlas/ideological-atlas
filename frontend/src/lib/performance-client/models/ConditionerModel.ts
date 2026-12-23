/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ConditionerRuleModel } from './ConditionerRuleModel';
export type ConditionerModel = {
  uuid: string;
  name: string;
  description?: string | null;
  type: string;
  accepted_values?: Array<string> | null;
  /**
   * The accepted values in the other language, in the same order.
   */
  accepted_values_translated?: Array<string> | null;
  /**
   * Whether several options can be chosen, joined by '|'.
   */
  multiple?: boolean | null;
  /**
   * Options that stand for others. Without any, it excludes all the rest.
   */
  option_groups?: Record<string, Array<string>> | null;
  condition_rules?: Array<ConditionerRuleModel>;
  source_axis_uuid?: string | null;
  /**
   * Derived context is active when the source axis answer is greater than this.
   */
  axis_min_value?: number | null;
  /**
   * Derived context is active when the source axis answer is lower than or equal to this.
   */
  axis_max_value?: number | null;
};
