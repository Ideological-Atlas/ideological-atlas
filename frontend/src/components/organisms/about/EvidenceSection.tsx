import { useTranslations } from 'next-intl';
import { SectionHeader } from '@/components/molecules/SectionHeader';
import { AlgorithmCard } from '@/components/molecules/about/AlgorithmCard';

export function EvidenceSection() {
  const t = useTranslations('AboutPage.evidence');

  return (
    <section id="method" className="mb-32 scroll-mt-24">
      <SectionHeader title={t('title')} subtitle={t('subtitle')} className="mb-16" />

      <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
        <AlgorithmCard title={t('sources_title')} description={t('sources_desc')} icon="menu_book" />
        <AlgorithmCard title={t('unknown_title')} description={t('unknown_desc')} icon="help" />
        <AlgorithmCard
          title={t('coverage_title')}
          description={t('coverage_desc')}
          icon="fact_check"
          formula={
            <div className="flex flex-col gap-1 text-center">
              <span>{t('coverage_formula_first')}</span>
              <span>{t('coverage_formula_last')}</span>
            </div>
          }
        />
      </div>

      <div className="bg-card border-border mt-6 rounded-2xl border p-6 shadow-sm">
        <h3 className="text-foreground font-bold">{t('opinion_title')}</h3>
        <p className="text-muted-foreground mt-2 text-sm leading-relaxed">{t('opinion_desc')}</p>
      </div>

      <div className="bg-card border-border mt-6 rounded-2xl border p-6 shadow-sm">
        <h3 className="text-foreground font-bold">{t('why_title')}</h3>
        <div className="text-muted-foreground mt-2 flex flex-col gap-3 text-sm leading-relaxed">
          <p>{t('why_p1')}</p>
          <p>{t('why_p2')}</p>
          <p>{t('why_p3')}</p>
        </div>
      </div>
    </section>
  );
}
