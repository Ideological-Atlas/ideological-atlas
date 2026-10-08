/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type Media = {
  path: string;
  original_path?: string | null;
  role: Media.role;
  alt_es: string;
  alt_en: string;
  source_url: string;
  author: string;
  license: string;
  license_url?: string;
  modifications?: string;
  framing?: string;
  fit?: Media.fit;
  style?: 'silhouette' | 'photograph' | 'symbol' | 'illustration' | 'adapted-symbol' | null;
};
export namespace Media {
  export enum role {
    PORTRAIT = 'portrait',
    SYMBOL = 'symbol',
    EDITORIAL = 'editorial',
  }
  export enum fit {
    CONTAIN = 'contain',
    COVER = 'cover',
  }
}
