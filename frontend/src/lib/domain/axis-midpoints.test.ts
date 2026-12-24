import { describe, expect, it } from 'vitest';
import { midpointWidth, nearestStance } from './axis-midpoints';

const midpoints = [
  { value: -50, label: 'Up to a limit' },
  { value: 25, label: 'On certain grounds' },
  { value: 75, label: 'Only if life is at risk' },
];
const ends = { left: 'Free', right: 'Banned' };

describe('nearestStance', () => {
  it('names the closest stance, whatever the side', () => {
    expect(nearestStance(-40, midpoints, ends)?.label).toBe('Up to a limit');
    expect(nearestStance(10, midpoints, ends)?.label).toBe('On certain grounds');
    expect(nearestStance(80, midpoints, ends)?.label).toBe('Only if life is at risk');
  });

  it('counts both ends', () => {
    expect(nearestStance(-100, midpoints, ends)?.label).toBe('Free');
    expect(nearestStance(95, midpoints, ends)?.label).toBe('Banned');
  });
});

describe('midpointWidth', () => {
  it('keeps the labels from touching each other or leaving the track', () => {
    expect(midpointWidth(midpoints)).toBe(25);
    expect(midpointWidth([{ value: 0, label: 'Mixed' }])).toBe(100);
    expect(
      midpointWidth([
        { value: -25, label: 'a' },
        { value: 0, label: 'b' },
      ]),
    ).toBe(12.5);
  });
});
