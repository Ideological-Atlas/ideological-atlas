/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { AxisMidpointModel } from './AxisMidpointModel';
import type { ConditionerRuleModel } from './ConditionerRuleModel';
export type AxisModel = {
  uuid: string;
  name: string;
  description?: string | null;
  left_label: string;
  right_label: string;
  /**
   * Named stances between both ends, when there are any.
   */
  midpoints?: Array<AxisMidpointModel>;
  condition_rules?: Array<ConditionerRuleModel>;
};
