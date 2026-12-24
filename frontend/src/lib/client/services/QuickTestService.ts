import type { CancelablePromise } from '../core/CancelablePromise';
import { OpenAPI } from '../core/OpenAPI';
import { request } from '../core/request';
import type { AxisMidpoint } from '@/lib/domain/axis-midpoints';

export interface QuickTestAxis {
  uuid: string;
  section_uuid: string;
  name: string;
  description: string | null;
  left_label: string | null;
  right_label: string | null;
  midpoints?: AxisMidpoint[];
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
