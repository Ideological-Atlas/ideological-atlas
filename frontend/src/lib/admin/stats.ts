export type DailyCount = { date: string; count: number };

export type AdminStats = {
  users: { total: number; verified: number; unverified: number };
  content: { entities: number; profiles: number };
  events: Record<string, DailyCount[]>;
  signups: DailyCount[];
} & Record<string, unknown>;

/** Steps of a visit, from the first page to having an account. */
export const FUNNEL = [
  'home_view',
  'test_started',
  'quick_test_completed',
  'discovery_viewed',
  'result_shared',
  'registered',
] as const;
export const OTHER_EVENTS = ['level_completed', 'comparison_viewed', 'entity_viewed'] as const;

export const total = (series: DailyCount[] = []) => series.reduce((sum, day) => sum + day.count, 0);

/** One entry per day up to `today`, with zeros where the API has nothing. */
export function fillDays(series: DailyCount[] = [], days: number, today = new Date()): DailyCount[] {
  const counts = new Map<string, number>();
  for (const { date, count } of series) counts.set(date.slice(0, 10), (counts.get(date.slice(0, 10)) ?? 0) + count);
  return Array.from({ length: days }, (_, index) => {
    const day = new Date(
      Date.UTC(today.getUTCFullYear(), today.getUTCMonth(), today.getUTCDate() - (days - 1 - index)),
    );
    const date = day.toISOString().slice(0, 10);
    return { date, count: counts.get(date) ?? 0 };
  });
}

/** A round number at or above the highest value, for the axis. */
export function niceMax(value: number): number {
  if (value <= 4) return 4;
  const power = 10 ** Math.floor(Math.log10(value));
  return [1, 2, 4, 5, 10].map(step => step * power).find(step => step >= value)!;
}
