import { expect, it } from 'vitest';
import { fillDays, niceMax, total } from './stats';

it('completa los días sin datos hasta hoy', () => {
  const days = fillDays([{ date: '2026-03-01', count: 3 }], 3, new Date('2026-03-02T23:30:00Z'));
  expect(days).toEqual([
    { date: '2026-02-28', count: 0 },
    { date: '2026-03-01', count: 3 },
    { date: '2026-03-02', count: 0 },
  ]);
  expect(total(days)).toBe(3);
});

it('redondea el máximo del eje', () => {
  expect([0, 4, 5, 11, 37, 41, 100, 760].map(niceMax)).toEqual([4, 4, 5, 20, 40, 50, 100, 1000]);
});
