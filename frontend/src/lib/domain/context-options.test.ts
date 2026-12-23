import { expect, it } from 'vitest';
import { toggleOption } from './context-options';

const faiths = ['All', 'All except mine', 'All of Islam', 'Sunni', 'Shia', 'Buddhism'];
const groups = { All: ['Sunni', 'Shia', 'Buddhism'], 'All except mine': [], 'All of Islam': ['Sunni', 'Shia'] };
const press = (...options: string[]) =>
  options.reduce((answer, option) => toggleOption(answer, option, faiths, groups), '');

it('adds and removes options in the order of the list', () => {
  expect(press('Buddhism', 'Sunni')).toBe('Sunni|Buddhism');
  expect(press('Buddhism', 'Sunni', 'Buddhism')).toBe('Sunni');
  expect(press('Sunni', 'Sunni')).toBe('');
});

it('never keeps two options that say the same', () => {
  expect(press('Sunni', 'Buddhism', 'All of Islam')).toBe('All of Islam|Buddhism');
  expect(press('All of Islam', 'Buddhism', 'Shia')).toBe('Shia|Buddhism');
  expect(press('All of Islam', 'All')).toBe('All');
  expect(press('Buddhism', 'All except mine')).toBe('All except mine');
  expect(press('All except mine', 'Buddhism')).toBe('Buddhism');
});
