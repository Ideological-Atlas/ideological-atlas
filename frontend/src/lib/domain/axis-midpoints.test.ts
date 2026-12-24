import { describe, expect, it } from 'vitest';
import { midpointWidth, nearestStances } from './axis-midpoints';

const midpoints = [
  { value: -50, label: 'Up to a limit' },
  { value: 25, label: 'On certain grounds' },
  { value: 75, label: 'Only if life is at risk' },
];
const ends = { left: 'Free', right: 'Banned' };
const labels = (position: number) => nearestStances(position, midpoints, ends).map(({ label }) => label);

describe('nearestStances', () => {
  it('names the closest stance, whatever the side', () => {
    expect(labels(-40)).toEqual(['Up to a limit']);
    expect(labels(10)).toEqual(['On certain grounds']);
    expect(labels(80)).toEqual(['Only if life is at risk']);
  });

  it('counts both ends', () => {
    expect(labels(-100)).toEqual(['Free']);
    expect(labels(95)).toEqual(['Banned']);
  });

  it('takes no side when the position is halfway between two stances', () => {
    expect(labels(50)).toEqual(['On certain grounds', 'Only if life is at risk']);
    expect(labels(-75)).toEqual(['Free', 'Up to a limit']);
  });

  it('ignores an end without a name', () => {
    expect(nearestStances(-100, midpoints, {}).map(({ label }) => label)).toEqual(['Up to a limit']);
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
