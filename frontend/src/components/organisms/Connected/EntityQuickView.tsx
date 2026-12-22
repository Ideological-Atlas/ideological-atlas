'use client';

import { useEffect, useRef } from 'react';
import { useTranslations } from 'next-intl';
import { EntityContent } from './EntityContent';

export function QuickView({ uuid, close }: { uuid: string; close: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const t = useTranslations('Connected');
  useEffect(() => {
    dialog.current?.showModal();
  }, []);
  return (
    <dialog
      ref={dialog}
      onClose={close}
      aria-label={t('quick_view')}
      onClick={e => {
        if (e.target === e.currentTarget) close();
      }}
      className="bg-background text-foreground border-border fixed inset-y-0 right-0 left-auto m-0 h-dvh max-h-dvh w-full max-w-xl border-l p-0 shadow-xl backdrop:bg-black/60"
    >
      <div className="bg-background sticky top-0 z-10 flex justify-end border-b px-5 py-3">
        <button
          autoFocus
          type="button"
          onClick={close}
          aria-label={t('close')}
          className="hover:bg-muted focus-visible:ring-ring inline-flex min-h-11 items-center gap-2 rounded-lg px-3 py-2 text-sm font-semibold transition-colors focus-visible:ring-2 focus-visible:outline-none"
        >
          {t('close')}
          <span aria-hidden="true" className="material-symbols-outlined text-lg">
            close
          </span>
        </button>
      </div>
      <div className="p-5 sm:p-8">
        <EntityContent uuid={uuid} />
      </div>
    </dialog>
  );
}
