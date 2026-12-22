'use client';

import { useEffect, useId, useRef, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { usePathname } from 'next/navigation';
import { Link } from '@/components/atoms/SmartLink';
import type { Me } from '@/lib/client/models/Me';

const ITEM_CLASS =
  'flex min-h-11 w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm font-medium transition-colors';

export function UserMenu({ user, onLogout }: { user: Me | null; onLogout: () => void }) {
  const t = useTranslations('Common');
  const tNavigation = useTranslations('Navigation');
  const locale = useLocale();
  const pathname = usePathname();
  const menuId = useId();
  const container = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  // Remembering where it was opened closes the menu by itself on navigation.
  const [openedAt, setOpenedAt] = useState<string>();
  const open = openedAt === pathname;

  useEffect(() => {
    if (!open) return;
    const closeOutside = (event: Event) => {
      if (!container.current?.contains(event.target as Node)) setOpenedAt(undefined);
    };
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key !== 'Escape') return;
      setOpenedAt(undefined);
      trigger.current?.focus();
    };
    document.addEventListener('pointerdown', closeOutside);
    document.addEventListener('focusin', closeOutside);
    document.addEventListener('keydown', closeOnEscape);
    return () => {
      document.removeEventListener('pointerdown', closeOutside);
      document.removeEventListener('focusin', closeOutside);
      document.removeEventListener('keydown', closeOnEscape);
    };
  }, [open]);

  return (
    <div ref={container} className="relative z-50">
      <button
        ref={trigger}
        type="button"
        aria-expanded={open}
        aria-controls={menuId}
        aria-label={tNavigation('user_menu', { name: user?.username ?? '' })}
        onClick={() => setOpenedAt(open ? undefined : pathname)}
        className="border-primary bg-secondary text-foreground hover:bg-secondary-hover flex size-11 items-center justify-center rounded-full border-2 text-xs font-bold transition-colors"
      >
        {user?.username ? user.username.slice(0, 2).toUpperCase() : '??'}
      </button>
      <div
        id={menuId}
        hidden={!open}
        className="border-border bg-card absolute top-full right-0 mt-3 w-56 rounded-xl border p-2 shadow-xl"
      >
        {user?.username && <p className="text-muted-foreground truncate px-3 py-2 text-xs">{user.username}</p>}
        <Link href={`/${locale}/profile`} className={`${ITEM_CLASS} text-foreground hover:bg-secondary`}>
          <span aria-hidden="true" className="material-symbols-outlined text-[18px]">
            person
          </span>
          {t('profile')}
        </Link>
        {user?.is_superuser && (
          <Link href={`/${locale}/admin`} className={`${ITEM_CLASS} text-foreground hover:bg-secondary`}>
            <span aria-hidden="true" className="material-symbols-outlined text-[18px]">
              shield
            </span>
            {tNavigation('admin')}
          </Link>
        )}
        <button
          type="button"
          onClick={onLogout}
          className={`${ITEM_CLASS} text-destructive hover:bg-destructive/10 dark:text-red-300`}
        >
          <span aria-hidden="true" className="material-symbols-outlined text-[18px]">
            logout
          </span>
          {t('logout')}
        </button>
      </div>
    </div>
  );
}
