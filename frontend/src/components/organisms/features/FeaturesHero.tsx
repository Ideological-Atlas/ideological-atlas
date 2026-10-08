'use client';

import { useLocale, useTranslations } from 'next-intl';
import { Link } from '@/components/atoms/SmartLink';
import { Button } from '@/components/atoms/Button';
import { MagneticBackground } from '@/components/molecules/MagneticBackground';

const atlasBranches = [
  { id: 'axes', icon: 'linear_scale', tone: 'blue', position: 'top-8 left-8' },
  { id: 'context', icon: 'tune', tone: 'purple', position: 'top-8 right-8' },
  { id: 'affinities', icon: 'compare_arrows', tone: 'green', position: 'bottom-8 left-8' },
  { id: 'sources', icon: 'menu_book', tone: 'amber', position: 'right-8 bottom-8' },
] as const;

const branchToneClasses = {
  blue: 'border-blue-400/30 bg-blue-400/10 text-blue-300',
  purple: 'border-purple-400/30 bg-purple-400/10 text-purple-300',
  green: 'border-primary/30 bg-primary/10 text-primary',
  amber: 'border-amber-400/30 bg-amber-400/10 text-amber-300',
} as const;

export function FeaturesHero() {
  const t = useTranslations('FeaturesPage');
  const locale = useLocale();

  return (
    <section className="border-border relative overflow-hidden border-b">
      <MagneticBackground />

      <div className="layout-content-container relative z-10 mx-auto grid w-full max-w-7xl min-w-0 items-center gap-16 px-6 py-20 md:px-10 md:py-28 lg:grid-cols-[minmax(0,0.95fr)_minmax(360px,0.8fr)] lg:gap-20 lg:px-12 lg:py-32">
        <div className="max-w-2xl min-w-0">
          <p className="text-primary mb-6 text-sm font-bold tracking-[0.16em] uppercase">{t('hero_kicker')}</p>
          <h1 className="text-foreground max-w-2xl text-4xl leading-[1.04] font-black tracking-[-0.045em] sm:text-5xl md:text-6xl lg:text-7xl">
            {t('hero_title')}
          </h1>
          <p className="text-muted-foreground mt-7 max-w-xl text-lg leading-8 md:text-xl">{t('hero_subtitle')}</p>

          <div className="mt-9 flex flex-wrap gap-3">
            <Link href={`/${locale}/atlas`}>
              <Button size="lg">{t('hero_primary_cta')}</Button>
            </Link>
            <Link href={`/${locale}/encyclopedia`}>
              <Button variant="outline" size="lg">
                {t('hero_secondary_cta')}
              </Button>
            </Link>
          </div>

          <div className="border-border mt-12 grid max-w-xl grid-cols-3 divide-x border-y py-4">
            <div className="px-3 first:pl-0">
              <p className="text-foreground text-xl font-black">4</p>
              <p className="text-muted-foreground mt-1 text-xs leading-4">{t('hero_stat_levels')}</p>
            </div>
            <div className="px-3">
              <p className="text-foreground text-xl font-black">5</p>
              <p className="text-muted-foreground mt-1 text-xs leading-4">{t('hero_stat_categories')}</p>
            </div>
            <div className="px-3 last:pr-0">
              <p className="text-foreground text-xl font-black">280</p>
              <p className="text-muted-foreground mt-1 text-xs leading-4">{t('hero_stat_axes')}</p>
            </div>
          </div>
        </div>

        <div
          role="img"
          aria-label={t('hero_diagram_label')}
          className="border-border bg-card/80 relative mx-auto aspect-square w-full max-w-[520px] rounded-[2rem] border p-4 shadow-2xl shadow-black/20 sm:p-8"
        >
          <div className="border-border/70 bg-background/80 relative h-full w-full overflow-hidden rounded-[1.5rem] border">
            <div className="absolute inset-0 bg-[radial-gradient(circle_at_center,transparent_18%,var(--color-background)_72%)]" />
            <div className="bg-primary/10 absolute top-1/2 left-1/2 h-48 w-48 -translate-x-1/2 -translate-y-1/2 rounded-full blur-3xl" />

            <div className="via-primary/50 absolute inset-1/2 h-px w-[72%] -translate-x-1/2 -translate-y-1/2 rotate-45 bg-gradient-to-r from-transparent to-transparent" />
            <div className="via-accent-strong/50 absolute inset-1/2 h-px w-[72%] -translate-x-1/2 -translate-y-1/2 -rotate-45 bg-gradient-to-r from-transparent to-transparent" />
            <div className="via-border absolute inset-1/2 h-[72%] w-px -translate-x-1/2 -translate-y-1/2 bg-gradient-to-b from-transparent to-transparent" />
            <div className="via-border absolute inset-1/2 h-px w-[72%] -translate-x-1/2 -translate-y-1/2 bg-gradient-to-r from-transparent to-transparent" />

            <div className="border-primary/40 bg-primary/10 absolute top-1/2 left-1/2 z-10 flex h-24 w-24 -translate-x-1/2 -translate-y-1/2 flex-col items-center justify-center rounded-full border shadow-[0_0_50px_rgba(51,143,57,0.2)] sm:h-36 sm:w-36">
              <span className="material-symbols-outlined text-primary text-2xl sm:text-3xl">explore</span>
              <span className="text-foreground mt-2 text-center text-xs leading-4 font-bold">
                {t('hero_diagram_title')}
              </span>
            </div>

            {atlasBranches.map(branch => (
              <div
                key={branch.id}
                className={`absolute ${branch.position} ${branchToneClasses[branch.tone]} flex max-w-[88px] flex-col gap-1.5 rounded-xl border p-2 shadow-lg backdrop-blur-sm sm:max-w-[132px] sm:gap-2 sm:p-4`}
              >
                <span className="material-symbols-outlined text-lg sm:text-xl">{branch.icon}</span>
                <span className="text-foreground text-xs leading-4 font-bold">{t(`diagram_nodes.${branch.id}`)}</span>
              </div>
            ))}

            <p className="text-muted-foreground absolute right-0 bottom-6 left-0 hidden px-10 text-center text-xs leading-5 sm:block">
              {t('hero_diagram_caption')}
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
