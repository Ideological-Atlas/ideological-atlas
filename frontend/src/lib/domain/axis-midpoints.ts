export interface AxisMidpoint {
  /** Where the stance sits, from -100 to 100. */
  value: number;
  label: string;
}

/** The named stance closest to a position, or both when it is halfway. Both ends count as stances too. */
export function nearestStances(
  position: number,
  midpoints: AxisMidpoint[],
  ends: { left?: string; right?: string },
): AxisMidpoint[] {
  const stances = [
    { value: -100, label: ends.left ?? '' },
    ...midpoints,
    { value: 100, label: ends.right ?? '' },
  ].filter(stance => stance.label);
  const distance = (stance: AxisMidpoint) => Math.abs(stance.value - position);
  const shortest = Math.min(...stances.map(distance));
  return stances.filter(stance => distance(stance) === shortest);
}

/** Widest share of the track, in percent, that every label can take without touching the next one. */
export function midpointWidth(midpoints: AxisMidpoint[]) {
  const values = midpoints.map(({ value }) => value).sort((a, b) => a - b);
  const gaps = values.slice(1).map((value, index) => value - values[index]);
  const toTheEdge = values.flatMap(value => [(100 - value) * 2, (value + 100) * 2]);
  return Math.min(...gaps, ...toTheEdge) / 2;
}
