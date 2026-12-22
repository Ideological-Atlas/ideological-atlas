'use client';

import { useState, useSyncExternalStore } from 'react';
import { useTranslations } from 'next-intl';
import { Button } from '@/components/atoms/Button';

const canShare = () => typeof navigator.share === 'function';
const never = () => () => undefined;

const NETWORKS = [
  {
    name: 'WhatsApp',
    href: (url: string, text: string) => `https://wa.me/?text=${encodeURIComponent(`${text} ${url}`)}`,
  },
  {
    name: 'X',
    href: (url: string, text: string) =>
      `https://x.com/intent/post?text=${encodeURIComponent(text)}&url=${encodeURIComponent(url)}`,
  },
  {
    name: 'Telegram',
    href: (url: string, text: string) =>
      `https://t.me/share/url?url=${encodeURIComponent(url)}&text=${encodeURIComponent(text)}`,
  },
];

export function ShareActions({ url, text }: { url: string; text: string }) {
  const t = useTranslations('Share');
  const native = useSyncExternalStore(never, canShare, () => false);
  const [copied, setCopied] = useState<'done' | 'failed'>();

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(url);
      setCopied('done');
      setTimeout(() => setCopied(undefined), 2500);
    } catch {
      setCopied('failed');
    }
  };

  return (
    <div className="space-y-4">
      {native && (
        <Button
          className="w-full"
          size="lg"
          onClick={() => {
            // Closing the system sheet rejects the promise; there is nothing to report.
            navigator.share({ title: t('title'), text, url }).catch(() => undefined);
          }}
        >
          <span aria-hidden="true" className="material-symbols-outlined mr-2 text-[20px]">
            ios_share
          </span>
          {t('native')}
        </Button>
      )}
      <ul className="grid grid-cols-3 gap-2">
        {NETWORKS.map(({ name, href }) => (
          <li key={name}>
            <a
              href={href(url, text)}
              target="_blank"
              rel="noopener noreferrer"
              aria-label={t('share_on', { name })}
              className="border-border bg-secondary/50 hover:bg-secondary flex min-h-11 items-center justify-center rounded-lg border px-2 text-sm font-bold transition-colors"
            >
              {name}
            </a>
          </li>
        ))}
      </ul>
      <div>
        <label htmlFor="share-url" className="text-muted-foreground mb-2 block text-xs font-bold uppercase">
          {t('link')}
        </label>
        <div className="flex gap-2">
          <input
            id="share-url"
            readOnly
            value={url}
            onFocus={event => event.target.select()}
            className="bg-secondary text-foreground border-border min-w-0 flex-1 rounded-lg border px-4 py-3 text-sm font-medium"
          />
          <Button onClick={copy}>
            <span aria-hidden="true" className="material-symbols-outlined mr-2 text-[18px]">
              {copied === 'done' ? 'check' : 'content_copy'}
            </span>
            {copied === 'done' ? t('copied') : t('copy')}
          </Button>
        </div>
        <p role="status" className="text-muted-foreground mt-2 min-h-5 text-sm">
          {copied === 'done' ? t('copied_help') : copied === 'failed' ? t('copy_failed') : ''}
        </p>
      </div>
    </div>
  );
}
