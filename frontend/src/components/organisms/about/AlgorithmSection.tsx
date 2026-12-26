import { useTranslations } from 'next-intl';
import { SectionHeader } from '@/components/molecules/SectionHeader';
import { AlgorithmCard } from '@/components/molecules/about/AlgorithmCard';
import { AggregationFlow } from '@/components/molecules/AggregationFlow';

export function AlgorithmSection() {
  const t = useTranslations('AboutPage');

  return (
    <section className="mb-32">
      <SectionHeader title={t('algorithm.title')} subtitle={t('algorithm.subtitle')} className="mb-16" />

      <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-2">
        <AlgorithmCard
          title={t('algorithm.indifference_title')}
          description={t('algorithm.indifference_desc')}
          icon="sentiment_neutral"
          formula={
            <div className="flex flex-col gap-1 text-center">
              <span>{t('algorithm.indifference_formula_both')}</span>
              <span>{t('algorithm.indifference_formula_one')}</span>
            </div>
          }
        />
        <AlgorithmCard
          title={t('algorithm.quadratic_title')}
          description={t('algorithm.quadratic_desc')}
          icon="function"
          formula={
            <div className="flex flex-col gap-1 text-[10px]">
              <span>{t('algorithm.quadratic_formula_overlap')}</span>
              <span>{t('algorithm.quadratic_formula_gap')}</span>
            </div>
          }
        />
        <AlgorithmCard
          title={t('algorithm.ideas_title')}
          description={t('algorithm.ideas_desc')}
          icon="balance"
          formula={
            <div className="flex flex-col gap-1 text-[10px]">
              <span>{t('algorithm.ideas_formula_score')}</span>
              <span>{t('algorithm.ideas_formula_weight')}</span>
            </div>
          }
        />
        <AlgorithmCard
          title={t('algorithm.modifiers_title')}
          description={t('algorithm.modifiers_desc')}
          icon="tune"
          formula={
            <div className="flex flex-col gap-1 text-center">
              <span>{t('algorithm.modifiers_formula_base')}</span>
              <span className="opacity-70">{t('algorithm.modifiers_formula_cap')}</span>
            </div>
          }
        />
      </div>

      <AggregationFlow
        title={t('algorithm.aggregation_title')}
        description={t('algorithm.aggregation_desc')}
        steps={[t('algorithm.step_axis'), t('algorithm.step_complexity'), t('algorithm.step_global')]}
      />
    </section>
  );
}
