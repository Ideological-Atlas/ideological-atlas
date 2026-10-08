import { useCallback, useEffect, useRef } from 'react';
import confetti from 'canvas-confetti';

export function prefersReducedMotion(): boolean {
  return typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

export function useConfetti() {
  const animation = useRef<number | null>(null);
  useEffect(
    () => () => {
      if (animation.current !== null) cancelAnimationFrame(animation.current);
      confetti.reset();
    },
    [],
  );
  const triggerConfetti = useCallback((customColors?: string[]): boolean => {
    // Reduced motion is an explicit user preference: the result view announces the
    // celebration without animation instead of firing a burst the visitor cannot see.
    if (prefersReducedMotion()) return false;
    if (animation.current !== null) cancelAnimationFrame(animation.current);
    let colors = customColors;

    if (!colors || colors.length === 0) {
      if (typeof window !== 'undefined') {
        const style = getComputedStyle(document.documentElement);
        const getHex = (prop: string) => style.getPropertyValue(prop).trim();

        const cssColors = [
          getHex('--primary'),
          getHex('--accent'),
          getHex('--secondary'),
          getHex('--destructive'),
          getHex('--strong-accent'),
        ].filter(c => c && c.startsWith('#'));

        if (cssColors.length > 0) {
          colors = cssColors;
        }
      }
    }

    if (!colors) {
      colors = ['#16a34a', '#3476d8', '#f1f5f9'];
    }

    const end = Date.now() + 900;

    const frame = () => {
      confetti({
        particleCount: 5,
        angle: 60,
        spread: 55,
        origin: { x: 0, y: 0.6 },
        colors: colors,
        disableForReducedMotion: true,
      });
      confetti({
        particleCount: 5,
        angle: 120,
        spread: 55,
        origin: { x: 1, y: 0.6 },
        colors: colors,
        disableForReducedMotion: true,
      });

      if (Date.now() < end) {
        animation.current = requestAnimationFrame(frame);
      }
    };

    frame();
    return true;
  }, []);

  return { triggerConfetti };
}
