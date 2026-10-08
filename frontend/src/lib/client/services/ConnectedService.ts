/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { ConnectedCatalogue } from '../models/ConnectedCatalogue';
import type { DiscoveryAffinityRequest } from '../models/DiscoveryAffinityRequest';
import type { EntityDetail } from '../models/EntityDetail';
import type { EntityPage } from '../models/EntityPage';
import type { Position } from '../models/Position';
import type { Profile } from '../models/Profile';
import type { ProfileComparisonResponse } from '../models/ProfileComparisonResponse';
import type { ProfileDetail } from '../models/ProfileDetail';
import type { RelatedEntity } from '../models/RelatedEntity';
import type { SectionJustifications } from '../models/SectionJustifications';
import type { CancelablePromise } from '../core/CancelablePromise';
import { OpenAPI } from '../core/OpenAPI';
import { request as __request } from '../core/request';
export class ConnectedService {
  /**
   * Upload Media
   * @returns any Successful Response
   * @throws ApiError
   */
  public static connectedMediaUpload(): CancelablePromise<Record<string, any>> {
    return __request(OpenAPI, {
      method: 'POST',
      url: '/api/admin/connected/media/upload/',
    });
  }
  /**
   * Entities List
   * @returns EntityPage Successful Response
   * @throws ApiError
   */
  public static entitiesList({
    search = '',
    entityType,
    tradition,
    topic,
    place,
    periodStart,
    periodEnd,
    limit = 24,
    offset,
  }: {
    search?: string;
    entityType?: string | null;
    tradition?: string | null;
    topic?: string | null;
    place?: string | null;
    periodStart?: number | null;
    periodEnd?: number | null;
    limit?: number;
    offset?: number;
  }): CancelablePromise<EntityPage> {
    return __request(OpenAPI, {
      method: 'GET',
      url: '/api/entities/',
      query: {
        search: search,
        entity_type: entityType,
        tradition: tradition,
        topic: topic,
        place: place,
        period_start: periodStart,
        period_end: periodEnd,
        limit: limit,
        offset: offset,
      },
      errors: {
        422: `Validation Error`,
      },
    });
  }
  /**
   * Entity Facets
   * @returns string Successful Response
   * @throws ApiError
   */
  public static entityFacets(): CancelablePromise<Record<string, Array<string>>> {
    return __request(OpenAPI, {
      method: 'GET',
      url: '/api/entities/facets/',
    });
  }
  /**
   * Entity Facet Labels
   * @returns string Successful Response
   * @throws ApiError
   */
  public static entityFacetLabels(): CancelablePromise<Record<string, string>> {
    return __request(OpenAPI, {
      method: 'GET',
      url: '/api/entities/facet-labels/',
    });
  }
  /**
   * Relationships
   * @returns RelatedEntity Successful Response
   * @throws ApiError
   */
  public static entityRelationships({ uuid }: { uuid: string }): CancelablePromise<Array<RelatedEntity>> {
    return __request(OpenAPI, {
      method: 'GET',
      url: '/api/entities/{uuid}/relationships/',
      path: {
        uuid: uuid,
      },
      errors: {
        422: `Validation Error`,
      },
    });
  }
  /**
   * Entity Detail
   * @returns EntityDetail Successful Response
   * @throws ApiError
   */
  public static entityDetail({ uuid }: { uuid: string }): CancelablePromise<EntityDetail> {
    return __request(OpenAPI, {
      method: 'GET',
      url: '/api/entities/{uuid}/',
      path: {
        uuid: uuid,
      },
      errors: {
        422: `Validation Error`,
      },
    });
  }
  /**
   * Profiles List
   * @returns Profile Successful Response
   * @throws ApiError
   */
  public static profilesList({ entityUuid }: { entityUuid?: string | null }): CancelablePromise<Array<Profile>> {
    return __request(OpenAPI, {
      method: 'GET',
      url: '/api/profiles/',
      query: {
        entity_uuid: entityUuid,
      },
      errors: {
        422: `Validation Error`,
      },
    });
  }
  /**
   * Profile Detail
   * @returns ProfileDetail Successful Response
   * @throws ApiError
   */
  public static profileDetail({ uuid }: { uuid: string }): CancelablePromise<ProfileDetail> {
    return __request(OpenAPI, {
      method: 'GET',
      url: '/api/profiles/{uuid}/',
      path: {
        uuid: uuid,
      },
      errors: {
        422: `Validation Error`,
      },
    });
  }
  /**
   * Profile Section Justifications
   * Detailed justifications of one section, read on demand.
   *
   * Long bilingual texts do not fit in the profile item, so they live in their
   * own items. When a section has not been generated yet the endpoint returns
   * the texts already stored in the profile with ``status: fallback`` so the
   * interface never shows an empty explanation.
   * @returns SectionJustifications Successful Response
   * @throws ApiError
   */
  public static profileSectionJustifications({
    uuid,
    section,
  }: {
    uuid: string;
    section: string;
  }): CancelablePromise<SectionJustifications> {
    return __request(OpenAPI, {
      method: 'GET',
      url: '/api/profiles/{uuid}/justifications/',
      path: {
        uuid: uuid,
      },
      query: {
        section: section,
      },
      errors: {
        422: `Validation Error`,
      },
    });
  }
  /**
   * Profile Positions
   * @returns Position Successful Response
   * @throws ApiError
   */
  public static profilePositions({ uuid }: { uuid: string }): CancelablePromise<Array<Position>> {
    return __request(OpenAPI, {
      method: 'GET',
      url: '/api/profiles/{uuid}/axes/',
      path: {
        uuid: uuid,
      },
      errors: {
        422: `Validation Error`,
      },
    });
  }
  /**
   * Profile Comparison
   * @returns ProfileComparisonResponse Successful Response
   * @throws ApiError
   */
  public static profileComparison({
    uuid,
    requestBody,
  }: {
    uuid: string;
    requestBody: DiscoveryAffinityRequest;
  }): CancelablePromise<ProfileComparisonResponse> {
    return __request(OpenAPI, {
      method: 'POST',
      url: '/api/profiles/{uuid}/comparison/',
      path: {
        uuid: uuid,
      },
      body: requestBody,
      mediaType: 'application/json',
      errors: {
        422: `Validation Error`,
      },
    });
  }
  /**
   * Editorial Coverage
   * @returns any Successful Response
   * @throws ApiError
   */
  public static connectedCoverageAudit(): CancelablePromise<Record<string, any>> {
    return __request(OpenAPI, {
      method: 'GET',
      url: '/api/admin/connected/coverage/',
    });
  }
  /**
   * Editorial Export
   * @returns ConnectedCatalogue Successful Response
   * @throws ApiError
   */
  public static connectedCatalogueExport(): CancelablePromise<ConnectedCatalogue> {
    return __request(OpenAPI, {
      method: 'GET',
      url: '/api/admin/connected/export/',
    });
  }
  /**
   * Editorial List
   * @returns any Successful Response
   * @throws ApiError
   */
  public static connectedEditorialList({ resource }: { resource: string }): CancelablePromise<Record<string, any>> {
    return __request(OpenAPI, {
      method: 'GET',
      url: '/api/admin/connected/{resource}/',
      path: {
        resource: resource,
      },
      errors: {
        422: `Validation Error`,
      },
    });
  }
  /**
   * Editorial Save
   * @returns any Successful Response
   * @throws ApiError
   */
  public static connectedEditorialSave({
    resource,
    uuid,
  }: {
    resource: string;
    uuid: string;
  }): CancelablePromise<Record<string, any>> {
    return __request(OpenAPI, {
      method: 'PUT',
      url: '/api/admin/connected/{resource}/{uuid}/',
      path: {
        resource: resource,
        uuid: uuid,
      },
      errors: {
        422: `Validation Error`,
      },
    });
  }
}
