import { useEffect, useRef } from 'react';

/**
 * Keeps the chosen item in sight inside a row that scrolls sideways.
 * It only moves the row, never the page: the item is the one marked with `data-selected="true"`.
 */
export function useKeepInSight<T extends HTMLElement>(selected: string | null | undefined) {
  const row = useRef<T>(null);

  useEffect(() => {
    const container = row.current;
    if (!container || container.scrollWidth <= container.clientWidth) return;
    const item = container.querySelector<HTMLElement>('[data-selected="true"]');
    if (!item) return;
    const start = item.getBoundingClientRect().left - container.getBoundingClientRect().left + container.scrollLeft;
    const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    container.scrollTo({
      left: start - (container.clientWidth - item.offsetWidth) / 2,
      behavior: calm ? 'auto' : 'smooth',
    });
  }, [selected]);

  return row;
}
