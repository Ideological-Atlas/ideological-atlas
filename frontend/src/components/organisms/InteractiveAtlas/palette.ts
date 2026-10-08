export const palette = {
  cover: '#124b43',
  spine: '#0b342f',
  paper: '#f3ead0',
  paperEdge: '#d9cbab',
  ink: '#3c6054',
  gold: '#d6ac5c',
  goldLight: '#ffe1a0',
  water: '#278e9f',
  waterDeep: '#176876',
  coast: '#82c2b9',
  land: '#c3d4a2',
  terraces: ['#b3c994', '#9bbd86', '#7fab79', '#63966b', '#468260', '#326e53', '#235c47', '#1e503f'],
  snow: '#f0ebce',
  roof: '#af6c48',
  stone: '#eadbb8',
} as const;

export const CHAPTERS = ['landscapes', 'connections', 'society'] as const;
export type Chapter = (typeof CHAPTERS)[number];
