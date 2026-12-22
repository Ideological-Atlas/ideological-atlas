import type { CompletedAnswer } from '../models/CompletedAnswer';
import type { AnswerData } from '@/types/atlas';
import type { CancelablePromise } from '../core/CancelablePromise';
import { OpenAPI } from '../core/OpenAPI';
import { request } from '../core/request';

export interface BulkAnswers {
  mode: 'fill' | 'overwrite';
  axis: { uuid: string; answer: AnswerData }[];
  conditioners: { uuid: string; value: string }[];
}

export interface BulkAnswersResult {
  saved_axes: number;
  saved_conditioners: number;
  skipped: number;
}

/** Hand-written (not regenerated): failures are reported by the page, never by a toast. */
export const AnswersSyncService = {
  putBulk({ mode, axis, conditioners }: BulkAnswers): CancelablePromise<BulkAnswersResult> {
    return request(OpenAPI, {
      method: 'PUT',
      url: '/api/answers/bulk/',
      body: {
        mode,
        axis: axis.map(({ uuid, answer }) => ({
          uuid,
          value: answer.is_indifferent ? null : answer.value,
          margin_left: answer.is_indifferent ? null : (answer.margin_left ?? 0),
          margin_right: answer.is_indifferent ? null : (answer.margin_right ?? 0),
          is_indifferent: answer.is_indifferent ?? false,
        })),
        conditioners,
      },
      mediaType: 'application/json',
      silent: true,
    });
  },
  /** Same as `answersCompletedRetrieve`; the page explains by itself that a link no longer works. */
  retrieveShared(uuid: string): CancelablePromise<CompletedAnswer> {
    return request(OpenAPI, {
      method: 'GET',
      url: '/api/answers/completed/{uuid}/',
      path: { uuid },
      silent: true,
    });
  },
  deleteAxis(uuid: string): CancelablePromise<void> {
    return request(OpenAPI, {
      method: 'DELETE',
      url: '/api/answers/axis/{uuid}/delete/',
      path: { uuid },
      silent: true,
    });
  },
  deleteConditioner(uuid: string): CancelablePromise<void> {
    return request(OpenAPI, {
      method: 'DELETE',
      url: '/api/answers/conditioner/{uuid}/delete/',
      path: { uuid },
      silent: true,
    });
  },
};
