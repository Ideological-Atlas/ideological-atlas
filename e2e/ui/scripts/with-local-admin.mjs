/** Isolated local E2E administrator. Never resets an existing account's password. */
import { randomBytes } from 'node:crypto';
import { execFileSync, spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const cwd = fileURLToPath(new URL('..', import.meta.url));
const suffix = randomBytes(8).toString('hex');
const account = { email: `atlas-check-${suffix}@example.test`, username: `check-${suffix}`, password: randomBytes(24).toString('base64url') };
const runPython = code => execFileSync('docker', ['exec', '-i', 'ideological_atlas_backend', 'uv', 'run', 'python', '-c', code], {
  input: JSON.stringify(account), encoding: 'utf8', stdio: ['pipe', 'pipe', 'pipe'],
});

let created = false;
try {
  runPython(`import json,sys
from app.repositories import users as repo
p=json.load(sys.stdin)
assert repo.get_by_email(p['email']) is None
repo.create_user(email=p['email'], username=p['username'], password=p['password'], is_verified=True, is_superuser=True)
`);
  created = true;
  const result = spawnSync('pnpm', ['exec', 'playwright', 'test', ...process.argv.slice(2)], {
    cwd, stdio: 'inherit', env: { ...process.env, E2E_BROWSER_CHANNEL: 'chrome', E2E_ADMIN_EMAIL: account.email, E2E_ADMIN_PASSWORD: account.password },
  });
  process.exitCode = result.status ?? 1;
} finally {
  if (created) {
    runPython(`import json,sys
from app.repositories import users as repo
p=json.load(sys.stdin)
user=repo.get_by_email(p['email'])
if user:
 assert user['username']==p['username']
 repo.delete_user(user['uuid'])
`);
    console.log('Temporary local test administrator removed. Existing accounts were not changed.');
  }
}
