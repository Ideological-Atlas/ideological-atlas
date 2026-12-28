import { useState, forwardRef } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { Input } from '@/components/atoms/Input';
import { Label } from '@/components/atoms/Label';
import { Link } from '@/components/atoms/SmartLink';

interface PasswordFieldProps extends Omit<React.ComponentProps<typeof Input>, 'error'> {
  label: string;
  error?: string;
  showForgotPassword?: boolean;
}

export const PasswordField = forwardRef<HTMLInputElement, PasswordFieldProps>(
  ({ label, error, id, showForgotPassword, disabled, ...props }, ref) => {
    const t = useTranslations('Auth');
    const locale = useLocale();
    const [showPassword, setShowPassword] = useState(false);

    return (
      <div className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
          <Label htmlFor={id}>{label}</Label>
          {showForgotPassword && (
            <Link
              href={`/${locale}/forgot-password`}
              className="text-primary hover:text-primary-hover text-xs font-medium hover:underline"
            >
              {t('forgot_password')}
            </Link>
          )}
        </div>
        <Input
          ref={ref}
          id={id}
          type={showPassword ? 'text' : 'password'}
          error={!!error}
          aria-invalid={!!error}
          aria-describedby={error ? `${id}-error` : undefined}
          disabled={disabled}
          startIcon={<span className="material-symbols-outlined text-[20px]">lock</span>}
          endIcon={
            <button
              type="button"
              onClick={() => setShowPassword(!showPassword)}
              disabled={disabled}
              aria-label={showPassword ? t('hide_password') : t('show_password')}
              className="text-muted-foreground hover:text-foreground focus-visible:ring-ring flex items-center justify-center rounded focus-visible:ring-2 focus-visible:outline-none"
            >
              <span className="material-symbols-outlined text-[20px]">
                {showPassword ? 'visibility_off' : 'visibility'}
              </span>
            </button>
          }
          {...props}
        />
        {error && (
          <p id={`${id}-error`} className="text-danger text-xs">
            {error}
          </p>
        )}
      </div>
    );
  },
);
PasswordField.displayName = 'PasswordField';
