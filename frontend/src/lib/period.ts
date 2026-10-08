/** Display a dated stage without duplicating a single year. */
export function formatPeriod(start?: number | null, end?: number | null): string {
  if (start == null && end == null) return '';
  if (start === end) return String(start);
  if (start == null) return `…–${end}`;
  if (end == null) return `${start}–…`;
  return `${start}–${end}`;
}
