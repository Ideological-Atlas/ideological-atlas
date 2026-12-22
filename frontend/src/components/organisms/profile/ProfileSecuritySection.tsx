'use client';

import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { useLocale, useTranslations } from 'next-intl';
import { toast } from 'sonner';
import { changePasswordAction } from '@/actions/auth';
import { Button } from '@/components/atoms/Button';
import { Input } from '@/components/atoms/Input';
import { Label } from '@/components/atoms/Label';
import { PasswordField } from '@/components/molecules/PasswordField';
import { passwordSchema, type PasswordSchema } from '@/lib/schemas/profile';
import type { Me } from '@/lib/client/models/Me';
import { useAuthStore } from '@/store/useAuthStore';

const EMPTY: PasswordSchema = { current_password: '', new_password: '', confirm_password: '' };

export function ProfileSecuritySection({ user }: { user: Me }) {
  const t = useTranslations('Profile');
  const tAuth = useTranslations('Auth');
  const locale = useLocale();
  // Accounts created with Google set their first password without a previous one.
  const hasPassword = user.has_password ?? true;
  const {
    register,
    handleSubmit,
    setError,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<PasswordSchema>({ resolver: zodResolver(passwordSchema), defaultValues: EMPTY });

  // The schema gives message keys; the server, whole sentences.
  const message = (text?: string) => text && (text.includes(' ') ? text : tAuth(text));

  const onSubmit = async (data: PasswordSchema) => {
    if (hasPassword && !data.current_password) {
      setError('current_password', { message: 'required' });
      return;
    }
    const result = await changePasswordAction({
      currentPassword: data.current_password,
      newPassword: data.new_password,
      locale,
    }).catch(() => ({ success: false, errorBody: null }) as const);
    if (result.success) {
      useAuthStore.getState().setAccessToken(result.access);
      useAuthStore.getState().setUser({ ...user, has_password: true });
      reset(EMPTY);
      toast.success(t('password_changed'));
      return;
    }
    const fields = (['current_password', 'new_password'] as const).filter(field => result.errorBody?.[field]?.[0]);
    for (const field of fields) setError(field, { type: 'server', message: result.errorBody![field][0] });
    if (!fields.length) toast.error(t('password_error'));
  };

  return (
    <section id="security" className="bg-card border-border scroll-mt-28 rounded-2xl border p-6 shadow-sm md:p-8">
      <div className="border-border mb-6 border-b pb-4">
        <h2 className="text-foreground text-xl font-bold">{t('security_title')}</h2>
        <p className="text-muted-foreground mt-1 text-sm">{t('security_desc')}</p>
      </div>

      <div className="space-y-6">
        <div className="space-y-2">
          <Label htmlFor="email">{tAuth('email_label')}</Label>
          <Input id="email" value={user.email} readOnly className="bg-secondary/50" />
          <p className="text-muted-foreground flex items-center gap-2 text-sm">
            <span
              aria-hidden="true"
              className={`material-symbols-outlined text-[18px] ${user.is_verified ? 'text-primary' : 'text-amber-600 dark:text-amber-500'}`}
            >
              {user.is_verified ? 'verified' : 'mark_email_unread'}
            </span>
            {t(user.is_verified ? 'email_verified' : 'email_not_verified_warning')}
          </p>
        </div>

        <form onSubmit={handleSubmit(onSubmit)} className="bg-secondary/30 border-border/50 rounded-xl border p-6">
          <h3 className="text-foreground text-base font-bold">
            {t(hasPassword ? 'change_password_title' : 'set_password_title')}
          </h3>
          <p className="text-muted-foreground mt-1 mb-5 text-sm">
            {t(hasPassword ? 'change_password_help' : 'set_password_help')}
          </p>
          <input type="text" autoComplete="username" value={user.username} readOnly hidden />
          <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
            {hasPassword && (
              <div className="md:col-span-2">
                <PasswordField
                  id="current_password"
                  label={t('current_password_label')}
                  autoComplete="current-password"
                  error={message(errors.current_password?.message)}
                  {...register('current_password')}
                />
              </div>
            )}
            <PasswordField
              id="new_password"
              label={t('new_password_label')}
              autoComplete="new-password"
              error={message(errors.new_password?.message)}
              {...register('new_password')}
            />
            <PasswordField
              id="confirm_password"
              label={tAuth('confirm_password_label')}
              autoComplete="new-password"
              error={message(errors.confirm_password?.message)}
              {...register('confirm_password')}
            />
          </div>
          <Button type="submit" variant="outline" className="mt-5" isLoading={isSubmitting}>
            {t(hasPassword ? 'change_password_title' : 'set_password_title')}
          </Button>
        </form>
      </div>
    </section>
  );
}
