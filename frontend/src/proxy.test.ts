import { NextRequest } from 'next/server';
import { describe, expect, it } from 'vitest';
import proxy, { isSharedPage } from './proxy';

const visit = (path: string, headers: Record<string, string> = {}) =>
  proxy(new NextRequest(`https://ideologicalatlas.com${path}`, { headers }));

describe('proxy', () => {
  it('sends the www address to the main one and keeps the rest', () => {
    const response = visit('/es/compare?x=1', { 'x-forwarded-host': 'www.ideologicalatlas.com' });
    expect(response.status).toBe(308);
    expect(response.headers.get('location')).toBe('https://ideologicalatlas.com/es/compare?x=1');
  });

  it('sets no cookie on the pages the CDN shares', () => {
    for (const path of ['/es', '/en/encyclopedia', '/es/entities/pedro-sanchez', '/en/compare/pp-vs-vox']) {
      expect(visit(path).headers.get('set-cookie')).toBeNull();
    }
  });

  it('tells shared pages from personal ones', () => {
    expect(isSharedPage('/encyclopedia/index')).toBe(true);
    expect(isSharedPage('/entities/x/opengraph-image-abc')).toBe(true);
    expect(isSharedPage('/profile')).toBe(false);
    expect(isSharedPage('/entities/x/other')).toBe(false);
  });
});
