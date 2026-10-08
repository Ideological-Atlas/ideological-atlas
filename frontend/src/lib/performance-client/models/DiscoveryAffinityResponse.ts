/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { CategoryAvailability } from './CategoryAvailability';
import type { DiscoveryLevel } from './DiscoveryLevel';
import type { ProfileAffinity } from './ProfileAffinity';
export type DiscoveryAffinityResponse = {
  version: string;
  complexity: DiscoveryLevel | null;
  levels: Array<DiscoveryLevel>;
  categories: Record<string, Array<ProfileAffinity>>;
  thematic: Record<string, Array<ProfileAffinity>>;
  category_states: Record<string, string>;
  category_availability: Record<string, CategoryAvailability>;
  errors: Record<string, string>;
};
