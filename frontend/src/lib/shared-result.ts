import 'server-only';
import { env } from '@/env';
import type { CompletedAnswer } from '@/lib/client/models/CompletedAnswer';

const UUID = /^[0-9a-f]{8}-?([0-9a-f]{4}-?){3}[0-9a-f]{12}$/i;

/**
 * What a link preview may say about a shared result: the name of an author whose profile is public,
 * and nothing else. Any doubt (private, anonymous, missing or unreachable) gives the neutral preview.
 */
export async function sharedResultAuthor(uuid: string): Promise<string | null> {
  if (!UUID.test(uuid)) return null;
  try {
    const response = await fetch(`${env.NEXT_PUBLIC_API_BASE_URL}/api/answers/completed/${uuid}/`, {
      // Short, so a profile made private stops being named soon.
      next: { revalidate: 300 },
      signal: AbortSignal.timeout(8_000),
    });
    if (!response.ok) return null;
    const { completed_by: author } = (await response.json()) as Pick<CompletedAnswer, 'completed_by'>;
    return author?.is_public ? author.username : null;
  } catch {
    return null;
  }
}
