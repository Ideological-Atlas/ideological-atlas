type Compared = { score?: number | null; weight?: number | null };

/** Same mean as the ranking: a clash takes away, and the firm stances of the profile count more. */
export function ideaAffinity(rows: Compared[]): number {
  const weights = rows.reduce((sum, row) => sum + (row.weight ?? 0), 0);
  const total = rows.reduce((sum, row) => sum + (row.score ?? 0) * (row.weight ?? 0), 0);
  return weights ? Math.max(0, total / weights) : 0;
}
