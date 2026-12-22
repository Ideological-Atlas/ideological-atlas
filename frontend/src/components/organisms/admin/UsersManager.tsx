'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { useFormatter, useTranslations } from 'next-intl';
import { toast } from 'sonner';
import { Button } from '@/components/atoms/Button';
import { adminRequest } from '@/lib/admin/client';
import { useAuthStore } from '@/store/useAuthStore';
import { ConfirmDialog, inputClass, PanelError, PanelHeader, useAdminErrorText } from './shared';

type User = {
  uuid: string;
  email: string | null;
  username: string | null;
  is_verified: boolean;
  is_staff: boolean;
  is_active: boolean;
  date_joined: string | null;
};
type UserPage = { results: User[]; next_cursor: string | null };
type Pending = { kind: 'delete' | 'deactivate'; user: User };

const SEARCH_DELAY_MS = 350;

export function UsersManager() {
  const t = useTranslations('Admin');
  const format = useFormatter();
  const errorText = useAdminErrorText();
  const self = useAuthStore(state => state.user?.uuid);
  const [query, setQuery] = useState('');
  const [rows, setRows] = useState<User[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string>();
  const [failure, setFailure] = useState<unknown>();
  const [pending, setPending] = useState<Pending>();
  const latest = useRef(0);

  const load = useCallback(async (q: string, after?: string) => {
    const request = ++latest.current;
    setLoading(true);
    try {
      const params = new URLSearchParams({ q: q.trim(), limit: '25', ...(after && { cursor: after }) });
      const page = await adminRequest<UserPage>(`users/?${params}`);
      if (request !== latest.current) return;
      setRows(current => (after ? [...current, ...page.results] : page.results));
      setCursor(page.next_cursor);
      setFailure(undefined);
    } catch (caught) {
      if (request === latest.current) setFailure(caught);
    } finally {
      if (request === latest.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => void load(query), query ? SEARCH_DELAY_MS : 0);
    return () => clearTimeout(timer);
  }, [query, load]);

  const update = async (user: User, change: Partial<Pick<User, 'is_verified' | 'is_active'>>) => {
    const saved = await adminRequest<User>(`users/${user.uuid}/`, { method: 'PATCH', body: change });
    setRows(current => current.map(row => (row.uuid === saved.uuid ? saved : row)));
    toast.success(t('saved'));
  };
  const run = async (user: User, change: Parameters<typeof update>[1]) => {
    setBusy(user.uuid);
    try {
      await update(user, change);
      setFailure(undefined);
    } catch (caught) {
      setFailure(caught);
    } finally {
      setBusy(undefined);
    }
  };
  const remove = async (user: User) => {
    await adminRequest(`users/${user.uuid}/`, { method: 'DELETE' });
    setRows(current => current.filter(row => row.uuid !== user.uuid));
    toast.success(t('deleted'));
  };

  return (
    <section className="space-y-6">
      <PanelHeader title={t('nav_users')} description={t('users_help')} />
      <input
        type="search"
        className={`${inputClass} max-w-md`}
        placeholder={t('users_search')}
        aria-label={t('users_search')}
        value={query}
        onChange={event => setQuery(event.target.value)}
      />
      <PanelError onRetry={() => void load(query)}>{failure ? errorText(failure) : ''}</PanelError>
      <div className="border-border overflow-x-auto rounded-lg border" aria-busy={loading}>
        <table className="w-full min-w-[760px] text-left text-sm">
          <thead className="bg-secondary text-muted-foreground">
            <tr>
              {['users_account', 'users_joined', 'users_state', 'actions'].map(name => (
                <th key={name} scope="col" className="px-4 py-3 font-semibold">
                  {t(name)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-border divide-y">
            {rows.map(user => {
              const name = user.username || user.email || user.uuid;
              // The API refuses to touch administrators, oneself included.
              const isProtected = user.is_staff || user.uuid === self;
              return (
                <tr key={user.uuid}>
                  <td className="px-4 py-3">
                    <p className="font-semibold">{name}</p>
                    <p className="text-muted-foreground">{user.email}</p>
                  </td>
                  <td className="text-muted-foreground px-4 py-3 whitespace-nowrap">
                    {user.date_joined ? format.dateTime(new Date(user.date_joined), { dateStyle: 'medium' }) : '—'}
                  </td>
                  <td className="px-4 py-3">
                    <ul className="flex flex-wrap gap-1.5 text-xs font-semibold">
                      {[
                        user.is_staff && t('users_admin'),
                        t(user.is_verified ? 'users_verified' : 'users_unverified'),
                        !user.is_active && t('users_inactive'),
                      ]
                        .filter(Boolean)
                        .map(label => (
                          <li key={String(label)} className="bg-secondary rounded-full px-2.5 py-1">
                            {label}
                          </li>
                        ))}
                    </ul>
                  </td>
                  <td className="px-4 py-3">
                    {isProtected ? (
                      <span className="text-muted-foreground">{t('users_protected')}</span>
                    ) : (
                      <div className="flex flex-wrap gap-2">
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={busy === user.uuid}
                          onClick={() => void run(user, { is_verified: !user.is_verified })}
                        >
                          {t(user.is_verified ? 'users_unverify' : 'users_verify')}
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={busy === user.uuid}
                          onClick={() =>
                            user.is_active
                              ? setPending({ kind: 'deactivate', user })
                              : void run(user, { is_active: true })
                          }
                        >
                          {t(user.is_active ? 'users_deactivate' : 'users_activate')}
                        </Button>
                        <Button
                          size="sm"
                          variant="destructive"
                          disabled={busy === user.uuid}
                          onClick={() => setPending({ kind: 'delete', user })}
                        >
                          {t('delete')}
                        </Button>
                      </div>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {!rows.length && (
          <p className="text-muted-foreground p-6 text-center text-sm">
            {t(loading ? 'loading' : failure ? 'not_loaded' : 'users_none')}
          </p>
        )}
      </div>
      {cursor && (
        <Button variant="outline" isLoading={loading} onClick={() => void load(query, cursor)}>
          {t('show_more')}
        </Button>
      )}
      {pending?.kind === 'delete' && (
        <ConfirmDialog
          title={t('users_delete_title')}
          action={t('delete')}
          word={pending.user.username || pending.user.email || pending.user.uuid}
          onConfirm={() => remove(pending.user)}
          onClose={() => setPending(undefined)}
        >
          <p>{t('users_delete_help', { email: pending.user.email ?? pending.user.uuid })}</p>
        </ConfirmDialog>
      )}
      {pending?.kind === 'deactivate' && (
        <ConfirmDialog
          title={t('users_deactivate_title')}
          action={t('users_deactivate')}
          onConfirm={() => update(pending.user, { is_active: false })}
          onClose={() => setPending(undefined)}
        >
          <p>{t('users_deactivate_help', { email: pending.user.email ?? pending.user.uuid })}</p>
        </ConfirmDialog>
      )}
    </section>
  );
}
