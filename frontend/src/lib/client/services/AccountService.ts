import type { CancelablePromise } from '../core/CancelablePromise';
import { OpenAPI } from '../core/OpenAPI';
import { request } from '../core/request';

/** Hand-written (not regenerated): the forms show the errors next to their fields. */
export const AccountService = {
  exportData(): CancelablePromise<Record<string, unknown>> {
    return request(OpenAPI, { method: 'GET', url: '/api/me/export/', silent: true });
  },
  remove(body: { confirm: string; password?: string }): CancelablePromise<void> {
    return request(OpenAPI, {
      method: 'DELETE',
      url: '/api/me/',
      body,
      mediaType: 'application/json',
      silent: true,
    });
  },
};
