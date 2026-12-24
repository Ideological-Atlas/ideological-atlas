'use client';

import { useTranslations } from 'next-intl';
import { HeroSection } from '@/components/molecules/HeroSection';
import { FeatureSplit } from '@/components/molecules/FeatureSplit';
import { AlgorithmSection } from '@/components/organisms/about/AlgorithmSection';
import { EvidenceSection } from '@/components/organisms/about/EvidenceSection';
import { ContributeSection } from '@/components/organisms/about/ContributeSection';
import { HERO_IMAGE_SRC } from '@/lib/brand';

export function AboutView() {
  const t = useTranslations('AboutPage');
  const tCommon = useTranslations('Common');

  return (
    <div className="relative flex w-full flex-col overflow-hidden">
      <HeroSection
        title={t('hero.title')}
        subtitle={t('hero.subtitle')}
        primaryAction={{
          label: t('hero.contribute_btn'),
          href: '#contribute',
          icon: 'group_add',
        }}
      />

      <div className="bg-muted/40 border-border w-full border-t py-24">
        <div className="layout-content-container mx-auto w-full max-w-7xl px-6">
          <FeatureSplit
            title={t('story.title')}
            description={
              <>
                <p>{t('story.content_p1')}</p>
                <p>{t('story.content_p2')}</p>
              </>
            }
            imageSrc={HERO_IMAGE_SRC}
            imageAlt={tCommon('atlas_illustration_alt')}
            quote={t('story.quote')}
          />

          <AlgorithmSection />

          <EvidenceSection />

          <ContributeSection />
        </div>
      </div>
    </div>
  );
}
