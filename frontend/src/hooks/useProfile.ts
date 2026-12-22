import { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { useLocale, useTranslations } from 'next-intl';
import { useTheme } from 'next-themes';
import { useRouter, usePathname } from 'next/navigation';
import { toast } from 'sonner';
import { profileSchema, type ProfileSchema } from '@/lib/schemas/profile';
import { UsersService } from '@/lib/client/services/UsersService';
import { useAuthStore } from '@/store/useAuthStore';
import { AppearanceEnum } from '@/lib/client/models/AppearanceEnum';
import { ApiError } from '@/lib/client/core/ApiError';
import type { Me } from '@/lib/client/models/Me';

const THEMES = { [AppearanceEnum.AUTO]: 'system', [AppearanceEnum.LIGHT]: 'light', [AppearanceEnum.DARK]: 'dark' };

const toForm = (user: Me | null): ProfileSchema => ({
  username: user?.username ?? '',
  first_name: user?.first_name ?? '',
  last_name: user?.last_name ?? '',
  bio: user?.bio ?? '',
  appearance: user?.appearance ?? AppearanceEnum.AUTO,
  preferred_language: user?.preferred_language === 'en' ? 'en' : 'es',
  is_public: user?.is_public ?? false,
});

export function useProfile() {
  const { user, setUser } = useAuthStore();
  const t = useTranslations('Profile');
  const locale = useLocale();
  const router = useRouter();
  const pathname = usePathname();
  const { setTheme } = useTheme();
  const [isSuccess, setIsSuccess] = useState(false);

  const form = useForm<ProfileSchema>({ resolver: zodResolver(profileSchema), values: toForm(user) });

  useEffect(() => {
    // What is kept in the browser may be older than the account (another device, a verified email).
    UsersService.meRetrieve()
      .then(setUser)
      .catch(() => undefined);
  }, [setUser]);

  const onSubmit = async (data: ProfileSchema) => {
    setIsSuccess(false);
    try {
      const appearanceChanged = data.appearance !== user?.appearance;
      setUser(await UsersService.mePartialUpdate(data));
      if (appearanceChanged) setTheme(THEMES[data.appearance]);

      setIsSuccess(true);
      setTimeout(() => setIsSuccess(false), 3000);
      toast.success(t('saved'));

      if (data.preferred_language !== locale)
        router.push(pathname.replace(`/${locale}`, `/${data.preferred_language}`));
    } catch (error) {
      if (!(error instanceof ApiError) || !error.body || typeof error.body !== 'object') return;
      for (const [key, messages] of Object.entries(error.body as Record<string, unknown>))
        if (key in data && Array.isArray(messages))
          form.setError(key as keyof ProfileSchema, { type: 'server', message: String(messages[0]) });
    }
  };

  return {
    form,
    onSubmit: form.handleSubmit(onSubmit),
    onReset: () => form.reset(toForm(user)),
    isLoading: form.formState.isSubmitting,
    isDirty: form.formState.isDirty,
    isSuccess,
    user,
  };
}
