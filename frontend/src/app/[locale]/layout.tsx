import { setRequestLocale } from 'next-intl/server';
import { notFound } from 'next/navigation';
import type { Metadata, Viewport } from 'next';
import { Inter } from 'next/font/google';
import localFont from 'next/font/local';
import { ApiConfigProvider } from '@/providers/ApiConfigProvider';
import { AppLayout } from '@/providers/AppLayout';
import { I18nProvider } from '@/providers/I18nProvider';
import { MotionProvider } from '@/providers/MotionProvider';
import { ThemeProvider } from '@/providers/ThemeProvider';
import { isLocale, LOCALES, SITE_NAME, SITE_URL, toLocale } from '@/lib/seo';
import { ViewTransitions } from 'next-view-transitions';
import { Toaster } from 'sonner';
import '@/app/globals.css';

const inter = Inter({
  subsets: ['latin'],
  variable: '--font-inter',
});

/** Only the icons the site uses; `pnpm icons:update` rebuilds it. */
const icons = localFont({
  src: '../../assets/fonts/material-symbols-subset.woff2',
  variable: '--font-icons',
  display: 'block',
  adjustFontFallback: false,
});

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const name = SITE_NAME[toLocale((await params).locale)];
  return {
    metadataBase: new URL(SITE_URL),
    applicationName: name,
    title: { default: name, template: `%s | ${name}` },
    icons: {
      icon: [
        { url: '/favicon-32.png', type: 'image/png', sizes: '32x32' },
        { url: '/logo.svg', type: 'image/svg+xml', sizes: 'any' },
      ],
    },
  };
}

export const viewport: Viewport = {
  themeColor: [
    { media: '(prefers-color-scheme: light)', color: '#ffffff' },
    { media: '(prefers-color-scheme: dark)', color: '#020617' },
  ],
};

export function generateStaticParams() {
  return LOCALES.map(locale => ({ locale }));
}

export default async function LocaleLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  setRequestLocale(locale);

  return (
    <ViewTransitions>
      <html lang={locale} suppressHydrationWarning>
        <body
          className={`${inter.variable} ${icons.variable} bg-background text-foreground overflow-x-hidden font-sans`}
        >
          <I18nProvider locale={locale}>
            <ApiConfigProvider>
              <ThemeProvider attribute="class" defaultTheme="system" enableSystem disableTransitionOnChange>
                <MotionProvider>
                  <AppLayout>{children}</AppLayout>
                </MotionProvider>
                <Toaster position="top-center" richColors />
              </ThemeProvider>
            </ApiConfigProvider>
          </I18nProvider>
        </body>
      </html>
    </ViewTransitions>
  );
}
