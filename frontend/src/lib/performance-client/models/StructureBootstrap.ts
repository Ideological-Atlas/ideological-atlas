/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { AxisModel } from './AxisModel';
import type { ComplexityModel } from './ComplexityModel';
import type { ConditionerModel } from './ConditionerModel';
import type { SectionModel } from './SectionModel';
export type StructureBootstrap = {
  version: string;
  complexities: Array<ComplexityModel>;
  sections: Record<string, Array<SectionModel>>;
  axes: Record<string, Array<AxisModel>>;
  conditioners: Record<string, Array<ConditionerModel>>;
};
