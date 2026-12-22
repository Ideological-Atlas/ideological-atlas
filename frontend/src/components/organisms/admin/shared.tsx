'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';
import { Button } from '@/components/atoms/Button';
import { Modal } from '@/components/molecules/Modal';
import { AdminError } from '@/lib/admin/client';

export const inputClass =
  'border-border bg-background text-foreground focus-visible:border-primary focus-visible:ring-primary w-full rounded-md border px-3 py-2 text-sm font-normal outline-none focus-visible:ring-1 disabled:opacity-60';

/** Readable text for anything a request to the panel can throw. */
export function useAdminErrorText() {
  const t = useTranslations('Admin');
  return (error: unknown) => {
    if (!(error instanceof AdminError)) return t('error_network');
    if (error.status === 401) return t('error_session');
    if (error.status === 409) return error.message || t('error_conflict');
    if (error.status >= 500) return t('error_server');
    return error.message || t('error_request', { status: error.status });
  };
}

/** Names of fields and values, falling back to the raw name for the ones without a translation. */
export function useAdminLabels() {
  const t = useTranslations('Admin');
  return {
    field: (name: string) => (t.has(`fields.${name}`) ? t(`fields.${name}`) : name),
    option: (value: string) => (t.has(`options.${value}`) ? t(`options.${value}`) : value),
  };
}

export function PanelHeader({
  title,
  description,
  children,
}: {
  title: string;
  description?: string;
  children?: React.ReactNode;
}) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-4">
      <div className="space-y-1">
        <h1 className="text-foreground text-2xl font-bold">{title}</h1>
        {description && <p className="text-muted-foreground max-w-2xl text-sm">{description}</p>}
      </div>
      {children && <div className="flex flex-wrap items-center gap-2">{children}</div>}
    </header>
  );
}

export function PanelError({ children, onRetry }: { children: React.ReactNode; onRetry?: () => void }) {
  const t = useTranslations('Common');
  if (!children) return null;
  return (
    <div
      role="alert"
      className="border-destructive/40 bg-destructive/10 text-foreground flex flex-wrap items-center justify-between gap-3 rounded-md border px-3 py-2 text-sm break-words"
    >
      <span className="min-w-0">{children}</span>
      {onRetry && (
        <Button type="button" variant="outline" size="sm" onClick={onRetry}>
          {t('retry')}
        </Button>
      )}
    </div>
  );
}

/** Asks before doing something that is hard to undo. `word` has to be typed to confirm. */
export function ConfirmDialog({
  title,
  children,
  action,
  word,
  destructive = true,
  onConfirm,
  onClose,
}: {
  title: string;
  children?: React.ReactNode;
  action: string;
  word?: string;
  destructive?: boolean;
  /** Rejecting keeps the dialog open and shows why. */
  onConfirm: () => Promise<void> | void;
  onClose: () => void;
}) {
  const t = useTranslations('Admin');
  const tCommon = useTranslations('Common');
  const errorText = useAdminErrorText();
  const [typed, setTyped] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      await onConfirm();
      onClose();
    } catch (caught) {
      setError(errorText(caught));
      setBusy(false);
    }
  };

  return (
    <Modal isOpen onClose={onClose} title={title}>
      <form onSubmit={submit} className="space-y-5 p-6">
        {children && <div className="text-muted-foreground space-y-2 text-sm">{children}</div>}
        {word && (
          <label className="block space-y-1 text-sm">
            <span>{t('type_to_confirm', { word })}</span>
            <input
              className={inputClass}
              value={typed}
              onChange={event => setTyped(event.target.value)}
              autoComplete="off"
              autoCapitalize="none"
              spellCheck={false}
            />
          </label>
        )}
        <PanelError>{error}</PanelError>
        <div className="flex flex-wrap justify-end gap-3">
          <Button type="button" variant="ghost" onClick={onClose}>
            {tCommon('cancel')}
          </Button>
          <Button
            type="submit"
            variant={destructive ? 'destructive' : 'primary'}
            isLoading={busy}
            disabled={!!word && typed.trim() !== word}
          >
            {action}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
