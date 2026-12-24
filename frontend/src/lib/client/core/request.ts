/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import { ApiError } from '@/lib/client/core/ApiError';
import type { ApiRequestOptions } from '@/lib/client/core/ApiRequestOptions';
import type { ApiResult } from '@/lib/client/core/ApiResult';
import { CancelablePromise } from '@/lib/client/core/CancelablePromise';
import type { OnCancel } from '@/lib/client/core/CancelablePromise';
import type { OpenAPIConfig } from '@/lib/client/core/OpenAPI';
import { leaveIfPaused } from '@/lib/budget';
import { refreshAuthTokenClean } from '@/lib/client/auth/clean-actions';
import { toast } from 'sonner';

/** API Gateway answers within 29 s; wait slightly longer so its own error is the one reported. */
export const REQUEST_TIMEOUT_MS = 32_000;

/** `silent` callers show their own error instead of a toast. */
type RequestOptions = ApiRequestOptions & { readonly silent?: boolean };

export const isDefined = <T>(value: T | null | undefined): value is Exclude<T, null | undefined> => {
  return value !== undefined && value !== null;
};

export const isString = (value: any): value is string => {
  return typeof value === 'string';
};

export const isStringWithValue = (value: any): value is string => {
  return isString(value) && value !== '';
};

export const isBlob = (value: any): value is Blob => {
  return (
    typeof value === 'object' &&
    typeof value.type === 'string' &&
    typeof value.stream === 'function' &&
    typeof value.arrayBuffer === 'function' &&
    typeof value.constructor === 'function' &&
    typeof value.constructor.name === 'string' &&
    /^(Blob|File)$/.test(value.constructor.name) &&
    /^(Blob|File)$/.test(value[Symbol.toStringTag])
  );
};

export const isFormData = (value: any): value is FormData => {
  return value instanceof FormData;
};

export const base64 = (str: string): string => {
  try {
    return btoa(str);
  } catch (err) {
    // @ts-ignore
    return Buffer.from(str).toString('base64');
  }
};

export const getQueryString = (params: Record<string, any>): string => {
  const qs: string[] = [];

  const append = (key: string, value: any) => {
    qs.push(`${encodeURIComponent(key)}=${encodeURIComponent(String(value))}`);
  };

  const process = (key: string, value: any) => {
    if (isDefined(value)) {
      if (Array.isArray(value)) {
        value.forEach(v => {
          process(key, v);
        });
      } else if (typeof value === 'object') {
        Object.entries(value).forEach(([k, v]) => {
          process(`${key}[${k}]`, v);
        });
      } else {
        append(key, value);
      }
    }
  };

  Object.entries(params).forEach(([key, value]) => {
    process(key, value);
  });

  if (qs.length > 0) {
    return `?${qs.join('&')}`;
  }

  return '';
};

const getUrl = (config: OpenAPIConfig, options: ApiRequestOptions): string => {
  const encoder = config.ENCODE_PATH || encodeURI;

  const path = options.url
    .replace('{api-version}', config.VERSION)
    .replace(/{(.*?)}/g, (substring: string, group: string) => {
      if (options.path?.hasOwnProperty(group)) {
        return encoder(String(options.path[group]));
      }
      return substring;
    });

  const url = `${config.BASE}${path}`;
  if (options.query) {
    return `${url}${getQueryString(options.query)}`;
  }
  return url;
};

export const getFormData = (options: ApiRequestOptions): FormData | undefined => {
  if (options.formData) {
    const formData = new FormData();

    const process = (key: string, value: any) => {
      if (isString(value) || isBlob(value)) {
        formData.append(key, value);
      } else {
        formData.append(key, JSON.stringify(value));
      }
    };

    Object.entries(options.formData)
      .filter(([_, value]) => isDefined(value))
      .forEach(([key, value]) => {
        if (Array.isArray(value)) {
          value.forEach(v => process(key, v));
        } else {
          process(key, value);
        }
      });

    return formData;
  }
  return undefined;
};

type Resolver<T> = (options: ApiRequestOptions) => Promise<T>;

export const resolve = async <T>(options: ApiRequestOptions, resolver?: T | Resolver<T>): Promise<T | undefined> => {
  if (typeof resolver === 'function') {
    return (resolver as Resolver<T>)(options);
  }
  return resolver;
};

export const getHeaders = async (config: OpenAPIConfig, options: ApiRequestOptions): Promise<Headers> => {
  const [token, username, password, additionalHeaders] = await Promise.all([
    resolve(options, config.TOKEN),
    resolve(options, config.USERNAME),
    resolve(options, config.PASSWORD),
    resolve(options, config.HEADERS),
  ]);

  const headers = Object.entries({
    Accept: 'application/json',
    ...additionalHeaders,
    ...options.headers,
  })
    .filter(([_, value]) => isDefined(value))
    .reduce(
      (headers, [key, value]) => ({
        ...headers,
        [key]: String(value),
      }),
      {} as Record<string, string>,
    );

  if (isStringWithValue(token)) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  if (isStringWithValue(username) && isStringWithValue(password)) {
    const credentials = base64(`${username}:${password}`);
    headers['Authorization'] = `Basic ${credentials}`;
  }

  if (options.body !== undefined) {
    if (options.mediaType) {
      headers['Content-Type'] = options.mediaType;
    } else if (isBlob(options.body)) {
      headers['Content-Type'] = options.body.type || 'application/octet-stream';
    } else if (isString(options.body)) {
      headers['Content-Type'] = 'text/plain';
    } else if (!isFormData(options.body)) {
      headers['Content-Type'] = 'application/json';
    }
  }

  return new Headers(headers);
};

export const getRequestBody = (options: ApiRequestOptions): any => {
  if (options.body !== undefined) {
    if (options.mediaType?.includes('/json')) {
      return JSON.stringify(options.body);
    } else if (isString(options.body) || isBlob(options.body) || isFormData(options.body)) {
      return options.body;
    } else {
      return JSON.stringify(options.body);
    }
  }
  return undefined;
};

export const sendRequest = async (
  config: OpenAPIConfig,
  options: ApiRequestOptions,
  url: string,
  body: any,
  formData: FormData | undefined,
  headers: Headers,
  onCancel: OnCancel,
  controller = new AbortController(),
): Promise<Response> => {
  controller.signal.throwIfAborted();

  const request: RequestInit = {
    headers,
    body: body ?? formData,
    method: options.method,
    signal: controller.signal,
  };

  if (config.WITH_CREDENTIALS) {
    request.credentials = config.CREDENTIALS;
  }

  onCancel(() => controller.abort());

  return await fetch(url, request);
};

export const getResponseHeader = (response: Response, responseHeader?: string): string | undefined => {
  if (responseHeader) {
    const content = response.headers.get(responseHeader);
    if (isString(content)) {
      return content;
    }
  }
  return undefined;
};

export const getResponseBody = async (response: Response): Promise<any> => {
  if (response.status === 204) return undefined;
  const contentType = response.headers.get('Content-Type');
  if (!contentType) return undefined;
  const isJSON = contentType.toLowerCase().includes('/json') || contentType.toLowerCase().includes('+json');
  return isJSON ? response.json() : response.text();
};

export const catchErrorCodes = (options: ApiRequestOptions, result: ApiResult): void => {
  const errors: Record<number, string> = {
    400: 'Bad Request',
    401: 'Unauthorized',
    403: 'Forbidden',
    404: 'Not Found',
    500: 'Internal Server Error',
    502: 'Bad Gateway',
    503: 'Service Unavailable',
    ...options.errors,
  };

  const error = errors[result.status];
  if (error) {
    throw new ApiError(options, result, error);
  }

  if (!result.ok) {
    const errorStatus = result.status ?? 'unknown';
    const errorStatusText = result.statusText ?? 'unknown';
    const errorBody = (() => {
      try {
        return JSON.stringify(result.body, null, 2);
      } catch (e) {
        return undefined;
      }
    })();

    throw new ApiError(
      options,
      result,
      `Generic Error: status: ${errorStatus}; status text: ${errorStatusText}; body: ${errorBody}`,
    );
  }
};

const localized = (config: OpenAPIConfig, es: string, en: string) =>
  (config.HEADERS as Record<string, string> | undefined)?.['Accept-Language'] === 'es' ? es : en;

/**
 * Request method
 * @param config The OpenAPI configuration object
 * @param options The request options from the service
 * @returns CancelablePromise<T>
 * @throws ApiError
 */
export const request = <T>(config: OpenAPIConfig, options: RequestOptions): CancelablePromise<T> => {
  return new CancelablePromise(async (resolve, reject, onCancel) => {
    const controller = new AbortController();
    const timeout = setTimeout(() => {
      const error = new Error(
        localized(
          config,
          'La solicitud está tardando demasiado. Vuelve a intentarlo.',
          'The request is taking too long. Please try again.',
        ),
      );
      reject(error);
      controller.abort(error);
    }, REQUEST_TIMEOUT_MS);
    onCancel(() => {
      clearTimeout(timeout);
      controller.abort();
    });
    try {
      const url = getUrl(config, options);
      const formData = getFormData(options);
      const body = getRequestBody(options);
      const headers = await getHeaders(config, options);

      if (!onCancel.isCancelled) {
        let response = await sendRequest(config, options, url, body, formData, headers, onCancel, controller);

        if (response.status === 401 && typeof window !== 'undefined' && !options.url.startsWith('/api/token/')) {
          // Ends the local session only when the server rejects the refresh token.
          const refreshed = await refreshAuthTokenClean();

          if (onCancel.isCancelled) return;
          controller.signal.throwIfAborted();
          if (refreshed.success) {
            await response.body?.cancel();
            const newHeaders = await getHeaders(config, options);
            response = await sendRequest(config, options, url, body, formData, newHeaders, onCancel, controller);
          } else if (refreshed.reason === 'unavailable') {
            throw new Error(
              localized(
                config,
                'No hay conexión con el servidor. Vuelve a intentarlo.',
                'The server cannot be reached. Please try again.',
              ),
            );
          }
        }

        const responseBody = await getResponseBody(response);
        const responseHeader = getResponseHeader(response, options.responseHeader);

        const result: ApiResult = {
          url,
          ok: response.ok,
          status: response.status,
          statusText: response.statusText,
          body: responseHeader ?? responseBody,
        };

        catchErrorCodes(options, result);

        resolve(result.body);
      }
    } catch (error) {
      if (onCancel.isCancelled) return;
      // A stopped API answers 429 or 503, or nothing that the browser lets the page read.
      if (error instanceof ApiError ? [429, 503].includes(error.status) : error instanceof TypeError) {
        void leaveIfPaused(localized(config, 'es', 'en'));
      }
      if (options.silent) {
        reject(error);
        return;
      }
      if (typeof window !== 'undefined' && error instanceof ApiError) {
        if (error.status !== 401) {
          let message = 'An error occurred';

          if (error.body) {
            if (typeof error.body === 'string') {
              message = error.body;
            } else if (typeof error.body === 'object') {
              if (error.body.detail) message = error.body.detail;
              else if (error.body.message) message = error.body.message;
              else {
                const firstKey = Object.keys(error.body)[0];
                if (firstKey) {
                  const val = error.body[firstKey];
                  if (Array.isArray(val)) message = `${firstKey}: ${val[0]}`;
                  else message = `${firstKey}: ${val}`;
                }
              }
            }
          }

          toast.error(message);
        }
      } else if (typeof window !== 'undefined' && error instanceof Error) {
        toast.error(error.message);
      }

      reject(error);
    } finally {
      clearTimeout(timeout);
    }
  });
};
