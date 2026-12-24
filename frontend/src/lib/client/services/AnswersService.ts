/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { Affinity } from '../models/Affinity';
import type { CompletedAnswer } from '../models/CompletedAnswer';
import type { CompletedAnswerRequest } from '../models/CompletedAnswerRequest';
import type { ConditionerAnswerRead } from '../models/ConditionerAnswerRead';
import type { ConditionerAnswerUpsertRequest } from '../models/ConditionerAnswerUpsertRequest';
import type { PaginatedConditionerAnswerReadList } from '../models/PaginatedConditionerAnswerReadList';
import type { PaginatedUserAxisAnswerReadList } from '../models/PaginatedUserAxisAnswerReadList';
import type { UserAxisAnswerRead } from '../models/UserAxisAnswerRead';
import type { UserAxisAnswerUpsertRequest } from '../models/UserAxisAnswerUpsertRequest';
import type { CancelablePromise } from '../core/CancelablePromise';
import { OpenAPI } from '../core/OpenAPI';
import { request as __request } from '../core/request';
export class AnswersService {
  /**
   * List user axis answers by section
   * Returns the user's axis answers filtered by a specific ideology section.
   * @param sectionUuid UUID of the Ideology Section
   * @param limit Number of results to return per page.
   * @param offset The initial index from which to return the results.
   * @returns PaginatedUserAxisAnswerReadList
   * @throws ApiError
   */
  public static answersAxisListList(
    sectionUuid: string,
    limit?: number,
    offset?: number,
  ): CancelablePromise<PaginatedUserAxisAnswerReadList> {
    return __request(OpenAPI, {
      method: 'GET',
      url: '/api/answers/axis/{section_uuid}/list/',
      path: {
        section_uuid: sectionUuid,
      },
      query: {
        limit: limit,
        offset: offset,
      },
    });
  }
  /**
   * Upsert axis answer
   * Creates or updates the user's answer for a specific axis defined by UUID in URL. Allows marking answer as indifferent (null value).
   * @param uuid UUID of the Axis to answer
   * @param requestBody
   * @returns UserAxisAnswerRead
   * @throws ApiError
   */
  public static answersAxisCreate(
    uuid: string,
    requestBody?: UserAxisAnswerUpsertRequest,
  ): CancelablePromise<UserAxisAnswerRead> {
    return __request(OpenAPI, {
      method: 'POST',
      url: '/api/answers/axis/{uuid}/',
      path: {
        uuid: uuid,
      },
      body: requestBody,
      mediaType: 'application/json',
    });
  }
  /**
   * Delete axis answer
   * Deletes the user's answer for the specific axis defined by UUID in URL.
   * @param uuid UUID of the Axis whose answer you want to delete
   * @returns void
   * @throws ApiError
   */
  public static answersAxisDeleteDestroy(uuid: string): CancelablePromise<void> {
    return __request(OpenAPI, {
      method: 'DELETE',
      url: '/api/answers/axis/{uuid}/delete/',
      path: {
        uuid: uuid,
      },
    });
  }
  /**
   * Calculate affinity with a Completed Answer
   * Calculates the ideological affinity (0-100%) between a source (Authenticated User or CompletedAnswer UUID) and a target CompletedAnswer.
   * @param targetAnswerUuid UUID of the target CompletedAnswer
   * @param sourceAnswerUuid UUID of the source CompletedAnswer (required if anonymous)
   * @returns Affinity
   * @throws ApiError
   */
  public static answersCompletedAffinityRetrieve(
    targetAnswerUuid: string,
    sourceAnswerUuid?: string,
  ): CancelablePromise<Affinity> {
    return __request(OpenAPI, {
      method: 'GET',
      url: '/api/answers/completed/{target_answer_uuid}/affinity/',
      path: {
        target_answer_uuid: targetAnswerUuid,
      },
      query: {
        source_answer_uuid: sourceAnswerUuid,
      },
    });
  }
  /**
   * Compare inline answers with a CompletedAnswer
   * Calculates the affinity between the answers in the body and a target CompletedAnswer, without storing them.
   * @param targetAnswerUuid UUID of the target CompletedAnswer
   * @param requestBody
   * @returns Affinity
   * @throws ApiError
   */
  public static answersCompletedAffinityCreate(
    targetAnswerUuid: string,
    requestBody: CompletedAnswerRequest,
  ): CancelablePromise<Affinity> {
    return __request(OpenAPI, {
      method: 'POST',
      url: '/api/answers/completed/{target_answer_uuid}/affinity/',
      path: {
        target_answer_uuid: targetAnswerUuid,
      },
      body: requestBody,
      mediaType: 'application/json',
    });
  }
  /**
   * Retrieve specific completed answer
   * Returns the details of a specific completed answer by its UUID.
   * @param uuid
   * @returns CompletedAnswer
   * @throws ApiError
   */
  public static answersCompletedRetrieve(uuid: string): CancelablePromise<CompletedAnswer> {
    return __request(OpenAPI, {
      method: 'GET',
      url: '/api/answers/completed/{uuid}/',
      path: {
        uuid: uuid,
      },
      errors: {
        404: `No response body`,
      },
    });
  }
  /**
   * Copy answers from Completed Answer to Profile
   * Copies all axis and conditioner answers from a specific Completed Answer to the authenticated user's active profile.
   * @param uuid UUID of the CompletedAnswer to copy
   * @returns any No response body
   * @throws ApiError
   */
  public static answersCompletedCopyCreate(uuid: string): CancelablePromise<any> {
    return __request(OpenAPI, {
      method: 'POST',
      url: '/api/answers/completed/{uuid}/copy/',
      path: {
        uuid: uuid,
      },
    });
  }
  /**
   * Generate completed answer snapshot
   * Generates a snapshot. If logged in, calculates from DB. If anonymous, expects 'axis' and 'conditioners' lists in body.
   * @param requestBody
   * @returns CompletedAnswer
   * @throws ApiError
   */
  public static answersCompletedGenerateCreate(
    requestBody?: CompletedAnswerRequest,
  ): CancelablePromise<CompletedAnswer> {
    return __request(OpenAPI, {
      method: 'POST',
      url: '/api/answers/completed/generate/',
      body: requestBody,
      mediaType: 'application/json',
    });
  }
  /**
   * Get latest completed answer
   * Returns the latest completed answer for the authenticated user as a single object. Returns 404 if no answer exists.
   * @returns CompletedAnswer
   * @throws ApiError
   */
  public static answersCompletedLatestRetrieve(): CancelablePromise<CompletedAnswer> {
    return __request(OpenAPI, {
      method: 'GET',
      url: '/api/answers/completed/latest/',
      errors: {
        404: `No response body`,
      },
    });
  }
  /**
   * List user conditioner answers by complexity
   * Returns the user's conditioner answers filtered by abstraction complexity (via sections or axes).
   * @param complexityUuid UUID of the Abstraction Complexity
   * @param limit Number of results to return per page.
   * @param offset The initial index from which to return the results.
   * @returns PaginatedConditionerAnswerReadList
   * @throws ApiError
   */
  public static answersConditionerListList(
    complexityUuid: string,
    limit?: number,
    offset?: number,
  ): CancelablePromise<PaginatedConditionerAnswerReadList> {
    return __request(OpenAPI, {
      method: 'GET',
      url: '/api/answers/conditioner/{complexity_uuid}/list/',
      path: {
        complexity_uuid: complexityUuid,
      },
      query: {
        limit: limit,
        offset: offset,
      },
    });
  }
  /**
   * Upsert conditioner answer
   * Creates or updates the user's answer for a specific conditioner defined by UUID in URL.
   * @param uuid UUID of the Conditioner to answer
   * @param requestBody
   * @returns ConditionerAnswerRead
   * @throws ApiError
   */
  public static answersConditionerCreate(
    uuid: string,
    requestBody: ConditionerAnswerUpsertRequest,
  ): CancelablePromise<ConditionerAnswerRead> {
    return __request(OpenAPI, {
      method: 'POST',
      url: '/api/answers/conditioner/{uuid}/',
      path: {
        uuid: uuid,
      },
      body: requestBody,
      mediaType: 'application/json',
    });
  }
  /**
   * Delete conditioner answer
   * Deletes the user's answer for the specific conditioner defined by UUID in URL.
   * @param uuid UUID of the Conditioner whose answer you want to delete
   * @returns void
   * @throws ApiError
   */
  public static answersConditionerDeleteDestroy(uuid: string): CancelablePromise<void> {
    return __request(OpenAPI, {
      method: 'DELETE',
      url: '/api/answers/conditioner/{uuid}/delete/',
      path: {
        uuid: uuid,
      },
    });
  }
}
