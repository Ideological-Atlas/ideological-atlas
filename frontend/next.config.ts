import createNextIntlPlugin from 'next-intl/plugin';
import type { NextConfig } from 'next';

import './root-env';
import './src/env';

const withNextIntl = createNextIntlPlugin('./src/i18n/request.ts');

// CloudFront rewrites the Host header to the Lambda function URL, so Next cannot match the Origin
// of the Server Actions against it and rejects the request with a 403. The public hosts are listed
// explicitly instead.
const serverActionOrigins = [
  process.env.FRONTEND_HOST,
  process.env.WWW_HOST,
  `localhost:${process.env.FRONTEND_PORT ?? '3000'}`,
].filter((origin): origin is string => Boolean(origin));

const securityHeaders = [
  { key: 'Strict-Transport-Security', value: 'max-age=31536000' },
  { key: 'X-Content-Type-Options', value: 'nosniff' },
  { key: 'X-Frame-Options', value: 'SAMEORIGIN' },
  { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
  { key: 'Permissions-Policy', value: 'camera=(), microphone=(), geolocation=()' },
];

const nextConfig: NextConfig = {
  poweredByHeader: false,
  distDir: process.env.NEXT_BUILD_DIR || '.next',
  agentRules: false,
  experimental: {
    serverActions: {
      allowedOrigins: serverActionOrigins,
    },
  },
  async headers() {
    return [{ source: '/:path*', headers: securityHeaders }];
  },
  images: {
    // Catalogue images get a new name when they change, so an optimised copy never goes stale.
    minimumCacheTTL: 31_536_000,
    dangerouslyAllowLocalIP: process.env.NODE_ENV !== 'production',
    remotePatterns: [
      {
        protocol: 'https',
        hostname: '*.googleusercontent.com',
      },
      {
        protocol: 'http',
        hostname: '*.googleusercontent.com',
      },
      {
        protocol: 'http',
        hostname: 'googleusercontent.com',
      },
      {
        protocol: 'http',
        hostname: 'localhost',
      },
      {
        protocol: 'https',
        hostname: 'localhost',
      },
      {
        protocol: 'https',
        hostname: process.env.NEXT_PUBLIC_MEDIA_HOST ?? 'media.ideologicalatlas.com',
      },
    ],
  },
};

export default withNextIntl(nextConfig);
