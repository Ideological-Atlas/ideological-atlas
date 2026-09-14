import fs from 'node:fs';
import path from 'node:path';

import { parse as parseEnv } from 'dotenv';

// The monorepo keeps a single .env at the repository root. Next.js only reads env files from this
// directory, so the public values (and the Google client id the API also uses) are loaded here.
// Values already present in the environment always win, which is what the production build needs.
const rootEnvPath = path.resolve(__dirname, '..', '.env');

if (fs.existsSync(rootEnvPath)) {
  for (const [key, value] of Object.entries(parseEnv(fs.readFileSync(rootEnvPath)))) {
    const sharedKeys = ['GOOGLE_CLIENT_ID', 'FRONTEND_HOST', 'WWW_HOST', 'FRONTEND_PORT'];
    if (key.startsWith('NEXT_PUBLIC_') || sharedKeys.includes(key)) {
      process.env[key] ??= value;
    }
  }
}

if (!process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID && process.env.GOOGLE_CLIENT_ID) {
  process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID = process.env.GOOGLE_CLIENT_ID;
}
