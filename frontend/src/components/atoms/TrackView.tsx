'use client';

import { useEffect } from 'react';
import { trackOnce, type AppEvent } from '@/lib/events';

/** Count that this page was opened, once per browser session. */
export function TrackView({ name }: { name: AppEvent }) {
  useEffect(() => trackOnce(name), [name]);
  return null;
}
