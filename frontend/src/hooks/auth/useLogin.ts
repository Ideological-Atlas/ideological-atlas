import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { useLocale } from 'next-intl';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { loginSchema, type LoginSchema } from '@/lib/schemas/auth';
import { loginAction } from '@/actions/auth';
import { startSession } from '@/lib/client/auth/sync-actions';
import { DEFAULT_LOGIN_REDIRECT } from '@/routes';

export function useLogin() {
  const locale = useLocale();
  const router = useRouter();
  const [globalError, setGlobalError] = useState<string | null>(null);

  const form = useForm<LoginSchema>({
    resolver: zodResolver(loginSchema),
    defaultValues: {
      username: '',
      password: '',
    },
  });

  const onSubmit = async (data: LoginSchema) => {
    setGlobalError(null);

    const result = await loginAction(data).catch(() => ({ success: false, error: 'network_error' }) as const);

    if (result.success && result.user && result.access) {
      await startSession(result.user, result.access);

      router.push(`/${locale}${DEFAULT_LOGIN_REDIRECT}`);
      router.refresh();
    } else {
      setGlobalError(result.error ?? 'login_error');
    }
  };

  return {
    form,
    globalError,
    onSubmit: form.handleSubmit(onSubmit),
    isLoading: form.formState.isSubmitting,
  };
}
