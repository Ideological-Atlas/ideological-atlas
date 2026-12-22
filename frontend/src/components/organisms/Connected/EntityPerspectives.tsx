'use client';

import { useId, useState } from 'react';
import { useTranslations } from 'next-intl';

export type PerspectiveType = 'neutral' | 'supporter' | 'detractor';

/** The three texts are always in the page, so a search engine reads all of them. */
export function EntityPerspectives({ texts }: { texts: Record<PerspectiveType, string> }) {
  const t = useTranslations('Encyclopedia');
  const connected = useTranslations('Connected');
  const [active, setActive] = useState<PerspectiveType>('neutral');
  const id = useId();
  const tabs: Array<{
    id: PerspectiveType;
    icon: string;
    colorClass: string;
    activeClass: string;
  }> = [
    {
      id: 'supporter',
      icon: 'thumb_up',
      colorClass: 'text-emerald-700 dark:text-emerald-400',
      activeClass: 'bg-affinity-identical/10 text-emerald-700 dark:text-emerald-400 ring-affinity-identical/40',
    },
    {
      id: 'neutral',
      icon: 'balance',
      colorClass: 'text-blue-700 dark:text-blue-300',
      activeClass: 'bg-affinity-compatible/10 text-blue-700 dark:text-blue-300 ring-affinity-compatible/40',
    },
    {
      id: 'detractor',
      icon: 'thumb_down',
      colorClass: 'text-red-700 dark:text-red-300',
      activeClass: 'bg-affinity-opposite/10 text-red-700 dark:text-red-300 ring-affinity-opposite/40',
    },
  ];
  return (
    <section className="space-y-4">
      <div
        role="tablist"
        aria-label={connected('perspectives')}
        className="bg-secondary/50 border-border grid grid-cols-3 gap-1 rounded-xl border p-1"
      >
        {tabs.map(tab => (
          <button
            key={tab.id}
            type="button"
            role="tab"
            id={`${id}-${tab.id}`}
            aria-controls={`${id}-${tab.id}-panel`}
            aria-selected={active === tab.id}
            tabIndex={active === tab.id ? 0 : -1}
            onClick={() => setActive(tab.id)}
            onKeyDown={event => {
              const index = tabs.findIndex(candidate => candidate.id === tab.id);
              const next =
                event.key === 'ArrowRight'
                  ? (index + 1) % 3
                  : event.key === 'ArrowLeft'
                    ? (index + 2) % 3
                    : event.key === 'Home'
                      ? 0
                      : event.key === 'End'
                        ? 2
                        : -1;
              if (next < 0) return;
              event.preventDefault();
              setActive(tabs[next].id);
              document.getElementById(`${id}-${tabs[next].id}`)?.focus({ preventScroll: true });
            }}
            className={`focus-visible:ring-ring flex min-h-20 min-w-0 flex-col items-center justify-center gap-1 rounded-lg px-2 py-2 transition-colors focus-visible:ring-2 focus-visible:ring-offset-1 focus-visible:outline-none ${active === tab.id ? `ring-1 ${tab.activeClass}` : 'text-muted-foreground hover:bg-background/70 hover:text-foreground'}`}
          >
            <span
              aria-hidden="true"
              className={`material-symbols-outlined text-2xl ${active === tab.id ? tab.colorClass : 'opacity-70'}`}
            >
              {tab.icon}
            </span>
            <span data-testid="perspective-label" className="text-[0.68rem] font-bold tracking-[0.12em] uppercase">
              {t(`tab_${tab.id}`)}
            </span>
          </button>
        ))}
      </div>
      {tabs.map(tab => (
        <div
          key={tab.id}
          id={`${id}-${tab.id}-panel`}
          role="tabpanel"
          aria-labelledby={`${id}-${tab.id}`}
          tabIndex={0}
          hidden={active !== tab.id}
          className="text-muted-foreground leading-relaxed whitespace-pre-line"
        >
          {texts[tab.id] || connected('perspective_missing')}
        </div>
      ))}
    </section>
  );
}
