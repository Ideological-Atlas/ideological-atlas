'use client';

import { useTranslations } from 'next-intl';
import { motion, AnimatePresence, type Variants } from 'framer-motion';
import { Skeleton } from '@/components/atoms/Skeleton';
import { AxisCard } from '@/components/molecules/AxisCard';
import type { IdeologyAxis } from '@/lib/client/models/IdeologyAxis';
import type { AnswerData, AnswerUpdatePayload } from '@/store/useAtlasStore';
import { useAuthStore } from '@/store/useAuthStore';

interface AxisListProps {
  axes: IdeologyAxis[];
  answers: Record<string, AnswerData>;
  ideologyJustifications?: Record<string, string>;
  myAnswers?: Record<string, AnswerData>;
  axisAffinityMap?: Record<string, { affinity: number | null; my_answer: AnswerData | null }>;
  targetUsername?: string;
  onSaveAnswer?: (uuid: string, data: AnswerUpdatePayload) => void;
  onDeleteAnswer?: (uuid: string) => void;
  isLoading: boolean;
  isLevelLoading: boolean;
  readOnly?: boolean;
  variant?: 'default' | 'other';
  customHexColor?: string;
}

const itemVariants: Variants = {
  hidden: { opacity: 0, y: 20 },
  visible: {
    opacity: 1,
    y: 0,
    transition: { type: 'spring', stiffness: 300, damping: 24 },
  },
  exit: {
    opacity: 0,
    scale: 0.98,
    transition: { duration: 0.2 },
  },
};

export function AxisList({
  axes,
  answers,
  ideologyJustifications = {},
  myAnswers,
  axisAffinityMap,
  targetUsername,
  onSaveAnswer,
  onDeleteAnswer,
  isLoading,
  isLevelLoading,
  readOnly = false,
  variant = 'default',
  customHexColor,
}: AxisListProps) {
  const t = useTranslations('Atlas');
  const { user } = useAuthStore();
  const viewerUsername = user?.username;

  if (isLoading) {
    return (
      <div className="flex flex-col gap-6">
        {Array.from({ length: 4 }).map((_, i) => (
          <Skeleton key={i} className="h-32 w-full rounded-xl" />
        ))}
      </div>
    );
  }

  if (!isLevelLoading && axes.length === 0) {
    return (
      <div className="border-border bg-secondary/20 flex h-40 items-center justify-center rounded-xl border border-dashed">
        <p className="text-muted-foreground">{t('no_questions')}</p>
      </div>
    );
  }

  const hasTargetUser = variant === 'other';

  return (
    <motion.div layout className="flex flex-col gap-6">
      <AnimatePresence mode="popLayout" initial={false}>
        {axes.map((axis, index) => {
          const names = axis.condition_rules.map(rule => {
            return rule.conditioner?.name || 'Unknown';
          });

          const storeAnswer = answers[axis.uuid];
          const comparisonData = axisAffinityMap ? axisAffinityMap[axis.uuid] : undefined;

          let primaryAnswer: AnswerData | undefined;
          let secondaryAnswer: AnswerData | undefined;
          let affinityValue: number | null | undefined = undefined;
          let effectiveVariant = variant;
          let activeCustomHexColor = customHexColor;
          let otherCustomColor = undefined;

          if (variant === 'other') {
            primaryAnswer = myAnswers ? myAnswers[axis.uuid] : undefined;
            secondaryAnswer = storeAnswer;
            affinityValue = comparisonData?.affinity;

            effectiveVariant = 'default';

            if (customHexColor) {
              activeCustomHexColor = undefined;
              otherCustomColor = customHexColor;
            }
          } else {
            primaryAnswer = storeAnswer;
            secondaryAnswer = undefined;
            effectiveVariant = 'default';
          }

          return (
            <motion.div key={axis.uuid} layout variants={itemVariants} initial="hidden" animate="visible" exit="exit">
              <AxisCard
                id={index === 0 ? 'atlas-first-axis' : undefined}
                axis={axis}
                onSave={onSaveAnswer}
                onDelete={onDeleteAnswer}
                answerData={primaryAnswer}
                otherAnswerData={secondaryAnswer}
                ideologyJustification={ideologyJustifications[axis.uuid]}
                affinity={affinityValue ?? undefined}
                viewerUsername={viewerUsername}
                targetUsername={targetUsername}
                hasTargetUser={hasTargetUser}
                dependencyNames={names}
                readOnly={readOnly}
                variant={effectiveVariant}
                customHexColor={activeCustomHexColor}
                otherCustomColor={otherCustomColor}
              />
            </motion.div>
          );
        })}
      </AnimatePresence>
    </motion.div>
  );
}
