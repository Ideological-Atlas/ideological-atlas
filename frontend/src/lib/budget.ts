/** Static page with the cost of the month. It is the only one that works while the site is paused. */
export const budgetPath = (locale: string) => `/budget/${locale === 'en' ? 'en' : 'es'}.html`;

const STATUS_PATH = '/budget/status.json';
const CHECK_EVERY_MS = 60_000;

let checkedAt = -Infinity;

/**
 * The budget guard also stops the API, so an open page only sees failed requests. After one of them,
 * look at the published status and leave for the budget page when the site is paused.
 */
export async function leaveIfPaused(locale: string): Promise<boolean> {
  if (typeof window === 'undefined' || Date.now() - checkedAt < CHECK_EVERY_MS) return false;
  checkedAt = Date.now();
  try {
    const response = await fetch(STATUS_PATH);
    if (!response.ok) return false;
    const { level } = (await response.json()) as { level?: string };
    if (!level || level === 'open') return false;
    window.location.assign(budgetPath(locale));
    return true;
  } catch {
    return false;
  }
}
