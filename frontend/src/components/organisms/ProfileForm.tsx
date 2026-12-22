'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { useTranslations, useLocale } from 'next-intl';
import { toast } from 'sonner';
import { AnswersSyncNotice } from '@/components/molecules/AnswersSyncNotice';
import { createSnapshot } from '@/hooks/features/atlas/useShareResult';
import { ApiError } from '@/lib/client/core/ApiError';
import { useProfile } from '@/hooks/useProfile';
import { Button } from '@/components/atoms/Button';
import { Label } from '@/components/atoms/Label';
import { AppearanceEnum } from '@/lib/client/models/AppearanceEnum';
import { ProfilePublicSection } from './profile/ProfilePublicSection';
import { ProfileDataSection } from './profile/ProfileDataSection';
import { ProfileSecuritySection } from './profile/ProfileSecuritySection';

const selectClass =
  'border-border bg-secondary/50 focus-visible:ring-primary h-12 w-full rounded-lg border px-4 text-sm font-semibold focus-visible:ring-2 focus-visible:outline-none';

export function ProfileForm() {
  const t = useTranslations('Profile');
  const tCommon = useTranslations('Common');
  const tShare = useTranslations('Share');
  const locale = useLocale();
  const { form, onSubmit, onReset, isLoading, isDirty, isSuccess, user } = useProfile();
  const router = useRouter();
  const [opening, setOpening] = useState(false);
  const {
    register,
    formState: { errors },
  } = form;

  if (!user) return null;

  const menuItems = [
    { id: 'public-profile', icon: 'person', label: t('public_profile') },
    { id: 'preferences', icon: 'tune', label: t('preferences_title') },
    { id: 'privacy', icon: 'visibility', label: t('privacy_title') },
    { id: 'security', icon: 'shield', label: t('security_title') },
    { id: 'data', icon: 'database', label: t('data_title') },
  ];

  const scrollToSection = (id: string) => {
    const element = document.getElementById(id);
    if (element) {
      element.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };

  /** The public page shows a fixed copy of the answers, so a fresh one is made first. */
  const openPublicProfile = async () => {
    setOpening(true);
    try {
      router.push(`/${locale}/answers/${await createSnapshot()}`);
    } catch (error) {
      if (!(error instanceof ApiError)) toast.error(tShare('failed'));
      setOpening(false);
    }
  };

  const displayBio = user.bio ? (user.bio.length > 255 ? user.bio.substring(0, 255) + '...' : user.bio) : '';

  return (
    <div className="mx-auto w-full max-w-6xl space-y-8 pb-20">
      <div className="bg-card border-border relative flex flex-col items-center justify-between gap-6 overflow-hidden rounded-2xl border p-6 shadow-sm md:flex-row md:p-8">
        <div className="from-primary via-accent to-primary absolute top-0 left-0 h-1 w-full bg-gradient-to-r opacity-50" />
        <div className="z-10 flex w-full items-center gap-6 md:w-auto">
          <div className="relative flex shrink-0 items-center justify-center">
            <div className="bg-card relative z-10 flex h-20 w-20 items-center justify-center rounded-full p-[4px]">
              <div className="from-primary/20 to-secondary text-primary flex h-full w-full items-center justify-center rounded-full bg-gradient-to-br text-3xl font-black shadow-inner">
                {user.username.slice(0, 2).toUpperCase()}
              </div>
            </div>
          </div>
          <div className="min-w-0 flex-1">
            <p className="text-foreground truncate text-2xl font-bold">{user.username}</p>
            <p className="text-muted-foreground mt-1 max-w-xl text-sm leading-relaxed break-words">{displayBio}</p>
          </div>
        </div>
        <Button className="shadow-primary/20 shrink-0 shadow-lg" onClick={openPublicProfile} isLoading={opening}>
          {t('view_public_profile')}
        </Button>
      </div>

      <div className="grid grid-cols-1 items-start gap-8 lg:grid-cols-12">
        <aside className="space-y-6 lg:sticky lg:top-24 lg:col-span-3">
          <div>
            <h2 className="text-muted-foreground mb-3 px-2 text-xs font-bold tracking-wider uppercase">
              {t('menu_configuration')}
            </h2>
            <nav className="flex flex-col gap-1">
              {menuItems.map(item => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => scrollToSection(item.id)}
                  className="text-muted-foreground hover:text-foreground hover:bg-secondary/50 group flex items-center gap-3 rounded-lg px-4 py-2.5 text-left text-sm font-medium transition-all"
                >
                  <span className="material-symbols-outlined group-hover:text-primary text-[20px] transition-colors">
                    {item.icon}
                  </span>
                  {item.label}
                </button>
              ))}
            </nav>
          </div>
        </aside>

        <div className="space-y-8 lg:col-span-9">
          <AnswersSyncNotice />
          <form onSubmit={onSubmit} className="space-y-8">
            <ProfilePublicSection register={register} errors={errors} />

            <section
              id="preferences"
              className="bg-card border-border scroll-mt-28 rounded-2xl border p-6 shadow-sm md:p-8"
            >
              <div className="border-border mb-6 border-b pb-4">
                <h2 className="text-foreground text-xl font-bold">{t('preferences_title')}</h2>
                <p className="text-muted-foreground mt-1 text-sm">{t('preferences_desc')}</p>
              </div>
              <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
                <div className="space-y-2">
                  <Label htmlFor="preferred_language">{t('language_label')}</Label>
                  <select id="preferred_language" {...register('preferred_language')} className={selectClass}>
                    <option value="es">Español</option>
                    <option value="en">English</option>
                  </select>
                </div>
                <div className="space-y-2">
                  <Label htmlFor="appearance">{t('appearance_label')}</Label>
                  <select id="appearance" {...register('appearance')} className={selectClass}>
                    {Object.values(AppearanceEnum).map(option => (
                      <option key={option} value={option}>
                        {t(`appearance_${option}`)}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            </section>

            <section
              id="privacy"
              className="bg-card border-border scroll-mt-28 rounded-2xl border p-6 shadow-sm md:p-8"
            >
              <div className="border-border mb-6 border-b pb-4">
                <h2 className="text-foreground text-xl font-bold">{t('privacy_title')}</h2>
                <p className="text-muted-foreground mt-1 text-sm">{t('privacy_desc')}</p>
              </div>
              <label className="bg-secondary/10 border-border/50 flex cursor-pointer items-start gap-4 rounded-xl border p-5">
                <input type="checkbox" {...register('is_public')} className="accent-primary mt-1 size-5 shrink-0" />
                <span className="space-y-1">
                  <span className="block font-semibold">{t('visibility_public_label')}</span>
                  <span className="text-muted-foreground block text-sm leading-relaxed">
                    {t('visibility_description')}
                  </span>
                </span>
              </label>
            </section>

            <div
              className={`bg-card/80 border-border z-20 flex justify-end gap-4 rounded-xl border p-4 backdrop-blur-md ${isDirty ? 'sticky bottom-6 shadow-2xl' : ''}`}
            >
              <Button type="button" variant="ghost" onClick={onReset} disabled={isLoading || !isDirty}>
                {tCommon('cancel')}
              </Button>
              <Button
                type="submit"
                size="lg"
                disabled={!isDirty && !isSuccess}
                isLoading={isLoading}
                className={isSuccess ? 'w-[180px] bg-green-600 hover:bg-green-700' : 'w-[180px]'}
              >
                {isSuccess ? (
                  <>
                    <span className="material-symbols-outlined mr-2 text-[18px]">check_circle</span>
                    {t('saved')}
                  </>
                ) : (
                  t('save_changes')
                )}
              </Button>
            </div>
          </form>
          <ProfileSecuritySection user={user} />
          <ProfileDataSection user={user} />
        </div>
      </div>
    </div>
  );
}
