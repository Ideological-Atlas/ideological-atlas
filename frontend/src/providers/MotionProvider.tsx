'use client';

import { MotionConfig } from 'framer-motion';

/** Framer Motion ignores `prefers-reduced-motion` unless it is told otherwise. */
export function MotionProvider({ children }: { children: React.ReactNode }) {
  return <MotionConfig reducedMotion="user">{children}</MotionConfig>;
}
