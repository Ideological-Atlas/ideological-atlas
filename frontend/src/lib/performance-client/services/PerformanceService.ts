/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { AffinityBatchRequest } from '../models/AffinityBatchRequest';
import type { AffinityBatchResponse } from '../models/AffinityBatchResponse';
import type { DiscoveryAffinityRequest } from '../models/DiscoveryAffinityRequest';
import type { DiscoveryAffinityResponse } from '../models/DiscoveryAffinityResponse';
import type { PersonalAnswers } from '../models/PersonalAnswers';
import type { StructureBootstrap } from '../models/StructureBootstrap';
import type { CancelablePromise } from '../core/CancelablePromise';
import { OpenAPI } from '../core/OpenAPI';
import { request as __request } from '../core/request';
export class PerformanceService {
  /**
   * Structure Bootstrap
   * @returns StructureBootstrap Successful Response
   * @throws ApiError
   */
  public static structureBootstrap(): CancelablePromise<StructureBootstrap> {
    return __request(OpenAPI, {
      method: 'GET',
      url: '/api/structure/bootstrap/',
    });
  }
  /**
   * Personal Answers
   * @returns PersonalAnswers Successful Response
   * @throws ApiError
   */
  public static personalAnswers(): CancelablePromise<PersonalAnswers> {
    return __request(OpenAPI, {
      method: 'GET',
      url: '/api/answers/me/',
    });
  }
  /**
   * Ideology Affinities
   * @returns AffinityBatchResponse Successful Response
   * @throws ApiError
   */
  public static ideologyAffinities({
    requestBody,
  }: {
    requestBody: AffinityBatchRequest;
  }): CancelablePromise<AffinityBatchResponse> {
    return __request(OpenAPI, {
      method: 'POST',
      url: '/api/ideologies/affinities/',
      body: requestBody,
      mediaType: 'application/json',
      errors: {
        422: `Validation Error`,
      },
    });
  }
  /**
   * Discovery Affinities
   * @returns DiscoveryAffinityResponse Successful Response
   * @throws ApiError
   */
  public static discoveryAffinities({
    requestBody,
  }: {
    requestBody: DiscoveryAffinityRequest;
  }): CancelablePromise<DiscoveryAffinityResponse> {
    return __request(OpenAPI, {
      method: 'POST',
      url: '/api/affinities/discovery/',
      body: requestBody,
      mediaType: 'application/json',
      errors: {
        422: `Validation Error`,
      },
    });
  }
}
