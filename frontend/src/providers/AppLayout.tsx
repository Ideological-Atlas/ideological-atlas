import { useTranslations } from 'next-intl';
import { Header } from '@/components/organisms/Header';
import { Footer } from '@/components/organisms/Footer';

interface AppLayoutProps {
  children: React.ReactNode;
}

/** Owns the only `<main>` of the page: views render a `div` or a `section` inside it. */
export function AppLayout({ children }: AppLayoutProps) {
  const t = useTranslations('Navigation');
  return (
    <div className="relative flex min-h-screen flex-col">
      <a
        href="#content"
        className="bg-background text-foreground sr-only z-[60] rounded-md px-4 py-2 font-semibold focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
      >
        {t('skip_to_content')}
      </a>
      <Header />
      <main id="content" tabIndex={-1} className="flex flex-1 flex-col outline-none">
        {children}
      </main>
      <Footer />
    </div>
  );
}
