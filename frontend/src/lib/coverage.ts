/** Share of the visitor's answers that a profile must also answer. Same rule as the API (`minimum_coverage`). */
export function minimumCoverage(complexity?: number, category?: string): number {
  if (complexity !== 4) return 0.7;
  return category === 'opinion' ? 0.2 : 0.3;
}
