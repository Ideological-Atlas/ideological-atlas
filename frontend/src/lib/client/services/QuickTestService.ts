import type { CancelablePromise } from '../core/CancelablePromise';
import { OpenAPI } from '../core/OpenAPI';
import { request } from '../core/request';

export interface QuickTestAxis {
  uuid: string;
  section_uuid: string;
  name: string;
  description: string | null;
  left_label: string | null;
  right_label: string | null;
}

export interface QuickTest {
  complexity_uuid: string;
  axes: QuickTestAxis[];
}

export const QuickTestService = {
  retrieve(): CancelablePromise<QuickTest> {
    return request(OpenAPI, { method: 'GET', url: '/api/structure/quick-test/', silent: true });
  },
};
