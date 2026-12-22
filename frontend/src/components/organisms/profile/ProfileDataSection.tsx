'use client';

import { useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { useRouter } from 'next/navigation';
import { toast } from 'sonner';
import { Button } from '@/components/atoms/Button';
import { FormField } from '@/components/molecules/FormField';
import { Modal } from '@/components/molecules/Modal';
import { PasswordField } from '@/components/molecules/PasswordField';
import { logoutAction } from '@/actions/auth';
import { ApiError } from '@/lib/client/core/ApiError';
import type { Me } from '@/lib/client/models/Me';
import { AccountService } from '@/lib/client/services/AccountService';
import { useAtlasStore } from '@/store/useAtlasStore';
import { useAuthStore } from '@/store/useAuthStore';

function DeleteAccountForm({ user, onCancel }: { user: Me; onCancel: () => void }) {
  const t = useTranslations('Profile');
  const tCommon = useTranslations('Common');
  const locale = useLocale();
  const router = useRouter();
  const hasPassword = user.has_password ?? true;
  const [confirm, setConfirm] = useState('');
  const [password, setPassword] = useState('');
  const [errors, setErrors] = useState<Record<string, string[]>>({});
  const [busy, setBusy] = useState(false);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setErrors({});
    setBusy(true);
    try {
      await AccountService.remove({ confirm: confirm.trim(), ...(hasPassword && { password }) });
    } catch (error) {
      const body = error instanceof ApiError && error.status === 400 ? error.body : null;
      if (body?.password || body?.confirm) setErrors(body);
      else toast.error(t('delete_failed'));
      setBusy(false);
      return;
    }
    // Nothing is left to save: forget the answers before the session, which would try to send them.
    useAtlasStore.getState().forgetAccountAnswers();
    useAuthStore.getState().expireSession();
    await logoutAction().catch(() => undefined);
    toast.success(t('delete_done'));
    router.replace(`/${locale}`);
  };

  return (
    <form onSubmit={submit} className="space-y-5 p-6">
      <p className="text-muted-foreground text-sm leading-relaxed">{t('delete_warning')}</p>
      <FormField
        id="delete-confirm"
        label={t('delete_confirm_label', { username: user.username })}
        value={confirm}
        onChange={event => setConfirm(event.target.value)}
        autoComplete="off"
        autoCapitalize="none"
        spellCheck={false}
        error={errors.confirm?.[0]}
      />
      {hasPassword && (
        <PasswordField
          id="delete-password"
          label={t('current_password_label')}
          value={password}
          onChange={event => setPassword(event.target.value)}
          autoComplete="current-password"
          error={errors.password?.[0]}
        />
      )}
      <div className="flex flex-wrap justify-end gap-3">
        <Button type="button" variant="ghost" onClick={onCancel}>
          {tCommon('cancel')}
        </Button>
        <Button
          type="submit"
          variant="destructive"
          isLoading={busy}
          disabled={confirm.trim() !== user.username || (hasPassword && !password)}
        >
          {t('delete_action')}
        </Button>
      </div>
    </form>
  );
}

export function ProfileDataSection({ user }: { user: Me }) {
  const t = useTranslations('Profile');
  const [exporting, setExporting] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const download = async () => {
    setExporting(true);
    try {
      const data = await AccountService.exportData();
      const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }));
      const link = document.createElement('a');
      link.href = url;
      link.download = `ideological-atlas-${new Date().toISOString().slice(0, 10)}.json`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch {
      toast.error(t('export_failed'));
    } finally {
      setExporting(false);
    }
  };

  return (
    <section id="data" className="bg-card border-border scroll-mt-28 rounded-2xl border p-6 shadow-sm md:p-8">
      <div className="border-border mb-6 border-b pb-4">
        <h2 className="text-foreground text-xl font-bold">{t('data_title')}</h2>
        <p className="text-muted-foreground mt-1 text-sm">{t('data_desc')}</p>
      </div>
      <div className="space-y-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h3 className="font-bold">{t('export_title')}</h3>
            <p className="text-muted-foreground text-sm">{t('export_help')}</p>
          </div>
          <Button variant="outline" className="shrink-0" onClick={download} isLoading={exporting}>
            {t('export_action')}
          </Button>
        </div>
        <div className="border-destructive/40 flex flex-col gap-4 rounded-xl border p-5 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h3 className="font-bold">{t('delete_title')}</h3>
            <p className="text-muted-foreground text-sm">{t('delete_help')}</p>
          </div>
          <Button variant="destructive" className="shrink-0" onClick={() => setDeleting(true)}>
            {t('delete_open')}
          </Button>
        </div>
      </div>
      <Modal isOpen={deleting} onClose={() => setDeleting(false)} title={t('delete_title')}>
        <DeleteAccountForm user={user} onCancel={() => setDeleting(false)} />
      </Modal>
    </section>
  );
}
