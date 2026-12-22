import { OpenAPI } from '@/lib/client/core/OpenAPI';

export type AppEvent =
  | 'home_view'
  | 'test_started'
  | 'quick_test_completed'
  | 'level_completed'
  | 'discovery_viewed'
  | 'result_shared'
  | 'registered'
  | 'comparison_viewed'
  | 'entity_viewed';

/** Do Not Track or Global Privacy Control: nothing is counted, not even anonymously. */
export function trackingRefused() {
  const { doNotTrack, globalPrivacyControl } = navigator as Navigator & { globalPrivacyControl?: boolean };
  return globalPrivacyControl === true || doNotTrack === '1' || doNotTrack === 'yes';
}

/** Add one to an anonymous daily counter. Only the name is sent, and a failure is never noticed. */
export function track(name: AppEvent) {
  try {
    if (typeof window === 'undefined' || trackingRefused()) return;
    void fetch(`${OpenAPI.BASE}/api/events/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name }),
      credentials: 'omit',
      referrerPolicy: 'no-referrer',
      keepalive: true,
    }).catch(() => undefined);
  } catch {
    // Statistics must never affect the page.
  }
}

/** Count an event once per browser session, or once per `item`. Only the name is ever sent. */
export function trackOnce(name: AppEvent, item = '') {
  const key = `atlas-event:${name}:${item}`;
  try {
    if (sessionStorage.getItem(key)) return;
    sessionStorage.setItem(key, '1');
  } catch {
    // Storage can be disabled; count the view anyway.
  }
  track(name);
}
