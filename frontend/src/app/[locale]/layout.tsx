import { setRequestLocale } from 'next-intl/server';
import { notFound } from 'next/navigation';
import type { Metadata } from 'next';
import { Inter } from 'next/font/google';
import { ApiConfigProvider } from '@/providers/ApiConfigProvider';
import { AppLayout } from '@/providers/AppLayout';
import { I18nProvider } from '@/providers/I18nProvider';
import { ThemeProvider } from '@/providers/ThemeProvider';
import { BuyMeACoffeeWidget } from '@/components/atoms/BuyMeACoffeeWidget';
import { ViewTransitions } from 'next-view-transitions';
import { Toaster } from 'sonner';
import '@/app/globals.css';

const inter = Inter({
  subsets: ['latin'],
  variable: '--font-inter',
});

export const metadata: Metadata = {
  title: 'Ideological Atlas',
  description:
    'Discover your affinities across political thought, movements, organisations, figures and historical regimes',
  icons: {
    icon: [
      { url: '/favicon-32.png', type: 'image/png', sizes: '32x32' },
      { url: '/logo.svg', type: 'image/svg+xml', sizes: 'any' },
    ],
  },
};

export function generateStaticParams() {
  return [{ locale: 'es' }, { locale: 'en' }];
}

export default async function LocaleLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!['es', 'en'].includes(locale)) notFound();
  setRequestLocale(locale);

  return (
    <ViewTransitions>
      <html lang={locale} suppressHydrationWarning>
        <head>
          {/* eslint-disable-next-line @next/next/no-page-custom-font, @next/next/google-font-display */}
          <link
            href="https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:opsz,wght,FILL,GRAD@20..48,100..700,0..1,-50..200&amp;display=block"
            rel="stylesheet"
          />
        </head>
        <body className={`${inter.variable} bg-background text-foreground overflow-x-hidden font-sans`}>
          <I18nProvider locale={locale}>
            <ApiConfigProvider>
              <ThemeProvider attribute="class" defaultTheme="system" enableSystem disableTransitionOnChange>
                <AppLayout>{children}</AppLayout>
                <Toaster position="top-center" richColors />
              </ThemeProvider>
            </ApiConfigProvider>
          </I18nProvider>
          <BuyMeACoffeeWidget />
        </body>
      </html>
    </ViewTransitions>
  );
}
