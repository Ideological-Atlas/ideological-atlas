'use client';

import { useTranslations, useLocale } from 'next-intl';
import { Button } from '../atoms/Button';
import { ThemeSwitch } from '../atoms/ThemeSwitch';
import { Link } from '@/components/atoms/SmartLink';
import Image from 'next/image';
import { clsx } from 'clsx';
import { useAuthStore } from '@/store/useAuthStore';
import { useAtlasStore } from '@/store/useAtlasStore';
import { useEffect, useState } from 'react';
import { useRouter, usePathname } from 'next/navigation';
import { motion, AnimatePresence } from 'framer-motion';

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
    if (isMobileMenuOpen) {
      document.body.style.overflow = 'hidden';
    } else {
      document.body.style.overflow = 'unset';
    }
    return () => {
      document.body.style.overflow = 'unset';
    };
  }, [isMobileMenuOpen]);

  const handleLogout = () => {
    logout();
    resetAtlas();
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
          <div className="hidden md:block">
            <ThemeSwitch />
          </div>
        </div>

        <div className="hidden flex-1 justify-end gap-8 lg:flex">
          <div className="flex items-center gap-9">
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
          </div>
          <div className="flex items-center gap-2">
            <Link href={`/${locale}/atlas`}>
              <Button variant="primary" className="max-w-[480px]">
                {tCommon('get_started')}
              </Button>
            </Link>

            {mounted && isAuthenticated ? (
              <div className="flex items-center gap-4">
                <div className="group relative z-50">
                  <button className="flex items-center justify-center focus:outline-none">
                    <div className="relative flex h-10 w-10 items-center justify-center">
                      <motion.div
                        animate={{ rotate: 360 }}
                        transition={{ repeat: Infinity, duration: 3, ease: 'linear' }}
                        className="absolute -inset-[2px] rounded-full"
                        style={{
                          background: `conic-gradient(from 0deg, var(--primary), var(--strong-accent), var(--primary))`,
                        }}
                      />
                      <div className="bg-background relative z-10 flex h-full w-full items-center justify-center rounded-full p-[2px]">
                        <div className="bg-secondary text-foreground border-border flex h-full w-full items-center justify-center rounded-full border text-xs font-bold">
                          {user?.username ? user.username.slice(0, 2).toUpperCase() : '??'}
                        </div>
                      </div>
                    </div>
                  </button>
                  <div className="border-border bg-card invisible absolute top-full right-0 mt-4 w-48 translate-y-2 rounded-xl border p-2 opacity-0 shadow-xl transition-all duration-200 group-hover:visible group-hover:translate-y-0 group-hover:opacity-100">
                    <div className="flex flex-col gap-1">
                      <Link href={`/${locale}/profile`}>
                        <div className="text-foreground hover:bg-secondary flex cursor-pointer items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium transition-colors">
                          <span className="material-symbols-outlined text-[18px]">person</span>
                          {tCommon('profile')}
                        </div>
                      </Link>
                      <button
                        onClick={handleLogout}
                        className="text-destructive hover:bg-destructive/10 flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm font-medium transition-colors"
                      >
                        <span className="material-symbols-outlined text-[18px]">logout</span>
                        {tCommon('logout')}
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            ) : (
              <Link href={`/${locale}/login`}>
                <Button variant="secondary" className="max-w-[480px]">
                  {tCommon('sign_in')}
                </Button>
              </Link>
            )}
          </div>
        </div>

        <div className="flex items-center gap-4 lg:hidden">
          <button
            onClick={() => setIsMobileMenuOpen(!isMobileMenuOpen)}
            className="text-foreground flex items-center justify-center p-2"
          >
            <span className="material-symbols-outlined text-[28px]">{isMobileMenuOpen ? 'close' : 'menu'}</span>
          </button>
        </div>
      </header>

      <AnimatePresence>
        {isMobileMenuOpen && (
          <motion.div
            initial={{ opacity: 0, y: -20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -20 }}
            transition={{ duration: 0.3, ease: 'easeInOut' }}
            className="bg-background fixed inset-x-0 top-[73px] z-40 flex h-[calc(100dvh-73px)] flex-col lg:hidden"
          >
            <nav className="flex-1 overflow-y-auto px-6 py-6">
              <div className="flex flex-col gap-6">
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
                          'block text-2xl font-bold transition-colors',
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
                <span className="text-muted-foreground font-medium">{tCommon('theme_select') || 'Tema'}</span>
                <ThemeSwitch />
              </div>
              {mounted && isAuthenticated ? (
                <div className="flex flex-col gap-4">
                  <Link href={`/${locale}/profile`}>
                    <Button variant="secondary" className="w-full justify-start gap-2">
                      <span className="material-symbols-outlined">person</span>
                      {tCommon('profile')}
                    </Button>
                  </Link>
                  <Button variant="destructive" className="w-full justify-start gap-2" onClick={handleLogout}>
                    <span className="material-symbols-outlined">logout</span>
                    {tCommon('logout')}
                  </Button>
                </div>
              ) : (
                <div className="flex flex-col gap-4">
                  <Link href={`/${locale}/login`}>
                    <Button variant="secondary" size="lg" className="w-full">
                      {tCommon('sign_in')}
                    </Button>
                  </Link>
                  <Link href={`/${locale}/atlas`}>
                    <Button variant="primary" size="lg" className="w-full shadow-lg">
                      {tCommon('get_started')}
                    </Button>
                  </Link>
                </div>
              )}
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
