'use client';

import type { Source } from '@/lib/client/models/Source';
import { domainOf, publicSources } from '@/lib/sources';

/**
 * One presentation for every documentary source in the connected atlas.
 * Internal method references (fixture imports) never reach this component.
 */
export function SourceList({
  sources,
  ids,
  emptyLabel,
  tone = 'compact',
}: {
  sources: Source[];
  ids?: string[];
  emptyLabel?: string;
  tone?: 'compact' | 'panel';
}) {
  const wanted = publicSources(sources, ids);
  if (!wanted.length) {
    return emptyLabel ? <p className="text-muted-foreground text-xs">{emptyLabel}</p> : null;
  }
  return (
    <ul className={tone === 'panel' ? 'space-y-3' : 'space-y-2'}>
      {wanted.map(source => {
        const domain = domainOf(source.url);
        return (
          <li
            key={source.uuid}
            id={`source-${source.uuid}`}
            className={tone === 'panel' ? 'border-border bg-card/60 rounded-xl border p-4' : 'text-sm'}
          >
            <a
              href={source.url}
              target="_blank"
              rel="noopener noreferrer"
              className="group flex min-w-0 items-start gap-2"
            >
              {domain ? (
                <span className="bg-secondary text-secondary-foreground mt-0.5 shrink-0 rounded-md px-2 py-0.5 text-[11px] font-semibold tracking-wide uppercase">
                  {domain}
                </span>
              ) : null}
              <span className="text-primary min-w-0 font-medium break-words underline underline-offset-4 group-hover:no-underline">
                {source.title}
                <span aria-hidden="true" className="ml-1 text-xs">
                  ↗︎
                </span>
              </span>
            </a>
            {source.publisher ? (
              <p className="text-muted-foreground mt-1 text-xs break-words">
                {source.publisher}
                {source.accessed ? ` · ${source.accessed}` : ''}
              </p>
            ) : null}
          </li>
        );
      })}
    </ul>
  );
}
