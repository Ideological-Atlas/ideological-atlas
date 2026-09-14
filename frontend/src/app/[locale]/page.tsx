import { setRequestLocale } from 'next-intl/server';
import { HomeTemplate } from '@/components/templates/HomeTemplate';
import { Hero } from '@/components/organisms/Hero';
import { Features } from '@/components/organisms/Features';
import { CTA } from '@/components/organisms/CTA';

export default async function Home({ params }: { params: Promise<{ locale: string }> }) {
  setRequestLocale((await params).locale);
  return <HomeTemplate hero={<Hero />} features={<Features />} cta={<CTA />} />;
}
