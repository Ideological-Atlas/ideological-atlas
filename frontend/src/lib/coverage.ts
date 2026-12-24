/** Share of the visitor's answers that a profile must also answer. Same rule as the API (`minimum_coverage`). */
export function minimumCoverage(complexity?: number): number {
  return complexity === 4 ? 0.3 : 0.7;
}
