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

const nextConfig: NextConfig = {
  distDir: process.env.NEXT_BUILD_DIR || '.next',
  agentRules: false,
  experimental: {
    serverActions: {
      allowedOrigins: serverActionOrigins,
    },
  },
  images: {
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
