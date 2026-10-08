/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */

export type IdeologyAxisDefinition = {
  readonly uuid: string;
  readonly axis_uuid: string;
  value?: number | null;
  margin_left?: number | null;
  margin_right?: number | null;
  /**
   * If true, the value is irrelevant/indifferent.
   */
  is_indifferent?: boolean;
  /**
   * Explanation of why the ideology takes this position.
   */
  justification?: string | null;
};
