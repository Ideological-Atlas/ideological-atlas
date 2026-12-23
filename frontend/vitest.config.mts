import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  test: {
    environment: 'node',
    env: {
      NEXT_PUBLIC_API_BASE_URL: 'http://localhost:8080',
      NEXT_PUBLIC_GOOGLE_CLIENT_ID: 'test',
    },
    // It imports `next/server` without the extension, which only a bundler resolves.
    server: { deps: { inline: ['next-intl'] } },
    include: ['src/**/*.test.{ts,tsx}'],
    // The scenes of the atlas are built for real, which is slow on a busy machine.
    testTimeout: 30_000,
  },
});
