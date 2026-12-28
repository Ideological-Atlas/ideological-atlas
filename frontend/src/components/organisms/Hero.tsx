'use client';

import { useTranslations, useLocale } from 'next-intl';
import { motion } from 'framer-motion';
import { button } from '@/components/atoms/button-variants';
import { Link } from '@/components/atoms/SmartLink';
import { AnswersLink } from '@/components/molecules/AnswersLink';
import { MagneticBackground } from '@/components/molecules/MagneticBackground';
import { SectionHeader } from '@/components/molecules/SectionHeader';
import { InteractiveAtlas } from '@/components/organisms/InteractiveAtlas/InteractiveAtlas';

export function Hero() {
  const t = useTranslations('Hero');
  const locale = useLocale();

  return (
    <div className="relative flex flex-1 justify-center overflow-hidden px-5 py-5 md:px-20 xl:px-40">
      <div className="hidden md:block">
        <MagneticBackground />
      </div>

      <div className="layout-content-container relative z-10 flex max-w-[1200px] flex-1 flex-col">
        <div className="@container">
          <div className="flex flex-col items-center gap-10 px-4 py-10 text-center lg:flex-row lg:gap-16 lg:text-left">
            <div className="flex flex-col items-center justify-center gap-6 lg:w-1/2 lg:items-start">
              <SectionHeader
                as="h1"
                title={t('title')}
                subtitle={t('subtitle')}
                align="left"
                className="items-center text-center lg:items-start lg:text-left"
                titleClassName="text-4xl md:text-5xl lg:text-6xl"
              />

              <motion.div
                initial={false}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.5, delay: 0.2 }}
                className="flex w-full flex-col gap-3 sm:w-auto sm:flex-row sm:flex-wrap sm:justify-center lg:justify-start"
              >
                <AnswersLink
                  to="affinities"
                  label={t('primary_cta')}
                  className={button({ size: 'lg', className: 'shadow-primary/20 w-full px-6 shadow-lg sm:w-auto' })}
                />
                <AnswersLink
                  to="atlas"
                  label={t('secondary_cta')}
                  className={button({ variant: 'outline', size: 'lg', className: 'w-full px-6 sm:w-auto' })}
                />
              </motion.div>
              <Link
                href={`/${locale}/encyclopedia`}
                className="text-primary -my-3 inline-flex min-h-11 items-center rounded-sm text-sm font-semibold underline-offset-4 hover:underline"
              >
                {t('encyclopedia_link')}
              </Link>
            </div>

            <InteractiveAtlas />
          </div>
        </div>
      </div>
    </div>
  );
}
