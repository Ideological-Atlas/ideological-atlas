'use client';

import { useTranslations, useLocale } from 'next-intl';
import { Button } from '../atoms/Button';
import { button } from '../atoms/button-variants';
import { ThemeSwitch } from '../atoms/ThemeSwitch';
import { LanguageSwitcher } from '../molecules/LanguageSwitcher';
import { UserMenu } from '../molecules/UserMenu';
import { AnswersLink } from '@/components/molecules/AnswersLink';
import { Link } from '@/components/atoms/SmartLink';
import Image from 'next/image';
import { clsx } from 'clsx';
import { useAuthStore } from '@/store/useAuthStore';
import { useAtlasStore } from '@/store/useAtlasStore';
import { useEffect, useState } from 'react';
import { useRouter, usePathname } from 'next/navigation';
import { motion, AnimatePresence } from 'framer-motion';

const DESKTOP_HEADER = '(min-width: 80rem)';

export function Header() {
  const t = useTranslations('Navigation');
  const tCommon = useTranslations('Common');
  const locale = useLocale();
  const router = useRouter();
  const pathname = usePathname();

  const { isAuthenticated, logout, user } = useAuthStore();
  const resetAtlas = useAtlasStore(state => state.reset);

  const [mounted, setMounted] = useState(false);
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => setMounted(true), 0);
    return () => clearTimeout(timer);
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => setIsMobileMenuOpen(false), 0);
    return () => clearTimeout(timer);
  }, [pathname]);

  useEffect(() => {
    // An empty value gives the body back its own classes when the menu closes.
    document.body.style.overflow = isMobileMenuOpen ? 'hidden' : '';
    return () => {
      document.body.style.overflow = '';
    };
  }, [isMobileMenuOpen]);

  useEffect(() => {
    const desktop = window.matchMedia(DESKTOP_HEADER);
    const closeOnDesktop = () => {
      if (desktop.matches) setIsMobileMenuOpen(false);
    };
    desktop.addEventListener('change', closeOnDesktop);
    return () => desktop.removeEventListener('change', closeOnDesktop);
  }, []);

  const handleLogout = () => {
    void logout().finally(resetAtlas);
    router.refresh();
    router.replace(`/${locale}`);
  };

  const navLinks = [
    { key: 'home', href: `/${locale}` },
    { key: 'features', href: `/${locale}/features` },
    { key: 'encyclopedia', href: `/${locale}/encyclopedia` },
    { key: 'about', href: `/${locale}/about` },
    { key: 'contribute', href: `/${locale}/contribute` },
  ];

  return (
    <div className="sticky top-0 z-50 flex w-full flex-col">
      <header className="bg-background border-border flex items-center justify-between border-b border-solid px-5 py-4 whitespace-nowrap md:px-10">
        <div className="text-foreground flex items-center gap-4 md:gap-6">
          <Link
            href={`/${locale}`}
            className="focus-visible:outline-primary flex items-center gap-3 rounded-sm outline-offset-4 hover:opacity-80 focus-visible:outline-2 active:opacity-70 md:gap-4"
          >
            <Image src="/logo.svg" unoptimized alt="" width={32} height={32} className="size-8 shrink-0" />
            <span className="text-base leading-tight font-bold tracking-[-0.015em] md:text-lg">
              {tCommon('ideological_atlas')}
            </span>
          </Link>
          <div className="bg-border/50 hidden h-6 w-px md:block"></div>
          <div className="hidden items-center gap-3 md:flex">
            <ThemeSwitch />
            <LanguageSwitcher />
          </div>
        </div>

        <div className="hidden flex-1 justify-end gap-6 xl:flex">
          <nav aria-label={t('main')} className="flex items-center gap-6">
            {navLinks.map(({ key, href }) => {
              const isActive = href !== '#' && (href === `/${locale}` ? pathname === href : pathname.startsWith(href));
              return (
                <Link
                  key={key}
                  href={href}
                  className={clsx(
                    'relative text-sm leading-normal transition-colors',
                    isActive ? 'text-primary font-bold' : 'hover:text-primary text-muted-foreground font-medium',
                  )}
                >
                  {t(key)}
                  {isActive && (
                    <motion.div
                      layoutId="nav-underline"
                      className="bg-primary absolute right-0 -bottom-1 left-0 h-0.5 rounded-full"
                    />
                  )}
                </Link>
              );
            })}
          </nav>
          <div className="flex items-center gap-2">
            <AnswersLink
              to="atlas"
              label={tCommon('get_started')}
              className={button({ variant: 'primary', className: 'max-w-[480px]' })}
            />

            {mounted && isAuthenticated ? (
              <UserMenu user={user} onLogout={handleLogout} />
            ) : (
              <Link href={`/${locale}/login`} className={button({ variant: 'secondary', className: 'max-w-[480px]' })}>
                {tCommon('sign_in')}
              </Link>
            )}
          </div>
        </div>

        <div className="flex items-center gap-4 xl:hidden">
          <button
            type="button"
            aria-label={t(isMobileMenuOpen ? 'close_menu' : 'open_menu')}
            aria-expanded={isMobileMenuOpen}
            aria-controls="mobile-menu"
            onClick={() => setIsMobileMenuOpen(!isMobileMenuOpen)}
            className="text-foreground flex size-11 items-center justify-center"
          >
            <span aria-hidden="true" className="material-symbols-outlined text-[28px]">
              {isMobileMenuOpen ? 'close' : 'menu'}
            </span>
          </button>
        </div>
      </header>

      <AnimatePresence>
        {isMobileMenuOpen && (
          <motion.div
            id="mobile-menu"
            initial={{ opacity: 0, y: -20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -20 }}
            transition={{ duration: 0.3, ease: 'easeInOut' }}
            className="bg-background fixed inset-x-0 top-[73px] z-40 flex h-[calc(100dvh-73px)] flex-col overflow-y-auto overscroll-contain xl:hidden"
          >
            <nav aria-label={t('main')} className="flex-[1_0_auto] px-6 py-6">
              <div className="flex flex-col gap-2">
                {navLinks.map(({ key, href }, i) => {
                  const isActive =
                    href !== '#' && (href === `/${locale}` ? pathname === href : pathname.startsWith(href));
                  return (
                    <motion.div
                      key={key}
                      initial={{ opacity: 0, x: -20 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: i * 0.1 }}
                    >
                      <Link
                        href={href}
                        onClick={() => setIsMobileMenuOpen(false)}
                        className={clsx(
                          'flex min-h-13 items-center text-2xl font-bold transition-colors',
                          isActive ? 'text-primary' : 'text-foreground',
                        )}
                      >
                        {t(key)}
                      </Link>
                    </motion.div>
                  );
                })}
              </div>
            </nav>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ delay: 0.4 }}
              className="border-border bg-background shrink-0 border-t p-6"
            >
              <div className="mb-4 flex items-center justify-between">
                <span className="text-muted-foreground font-medium">{tCommon('theme_select')}</span>
                <ThemeSwitch />
              </div>
              <div className="mb-4 flex items-center justify-between">
                <span className="text-muted-foreground font-medium">{t('language')}</span>
                <LanguageSwitcher />
              </div>
              {mounted && isAuthenticated ? (
                <div className="flex flex-col gap-4">
                  <AnswersLink
                    to="atlas"
                    label={tCommon('get_started')}
                    className={button({ variant: 'primary', size: 'lg', className: 'w-full shadow-lg' })}
                  />
                  <Link
                    href={`/${locale}/profile`}
                    className={button({ variant: 'secondary', className: 'w-full justify-start gap-2' })}
                  >
                    <span aria-hidden="true" className="material-symbols-outlined">
                      person
                    </span>
                    {tCommon('profile')}
                  </Link>
                  {user?.is_superuser && (
                    <Link
                      href={`/${locale}/admin`}
                      className={button({ variant: 'secondary', className: 'w-full justify-start gap-2' })}
                    >
                      <span aria-hidden="true" className="material-symbols-outlined">
                        shield
                      </span>
                      {t('admin')}
                    </Link>
                  )}
                  <Button variant="destructive" className="w-full justify-start gap-2" onClick={handleLogout}>
                    <span aria-hidden="true" className="material-symbols-outlined">
                      logout
                    </span>
                    {tCommon('logout')}
                  </Button>
                </div>
              ) : (
                <div className="flex flex-col gap-4">
                  <Link
                    href={`/${locale}/login`}
                    className={button({ variant: 'secondary', size: 'lg', className: 'w-full' })}
                  >
                    {tCommon('sign_in')}
                  </Link>
                  <AnswersLink
                    to="atlas"
                    label={tCommon('get_started')}
                    className={button({ variant: 'primary', size: 'lg', className: 'w-full shadow-lg' })}
                  />
                </div>
              )}
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
