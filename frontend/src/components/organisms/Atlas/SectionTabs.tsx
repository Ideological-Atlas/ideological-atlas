'use client';

import { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { clsx } from 'clsx';
import { Skeleton } from '@/components/atoms/Skeleton';
import { Portal } from '@/components/atoms/Portal';
import type { IdeologySection } from '@/lib/client/models/IdeologySection';
import { getAffinityBadgeStyles } from '@/lib/affinity-utils';
import { useTranslations } from 'next-intl';
import { useKeepInSight } from '@/hooks/useKeepInSight';

interface SectionTabsProps {
  sections: IdeologySection[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  isLoading: boolean;
  affinityMap?: Record<string, number | null>;
  variant?: 'default' | 'other';
  sectionProgressMap?: Record<string, number>;
}

interface SectionTabProps {
  section: IdeologySection;
  isSelected: boolean;
  onSelect: () => void;
  affinity?: number | null;
  variant: 'default' | 'other';
  index: number;
  progress?: number;
}

function SectionTab({ section, isSelected, onSelect, affinity, variant, index, progress }: SectionTabProps) {
  const [showTooltip, setShowTooltip] = useState(false);
  const tCommon = useTranslations('Common');
  const t = useTranslations('Atlas');
  const isOther = variant === 'other';

  const hasAffinity = affinity !== undefined && affinity !== null;
  const affinityStyle = hasAffinity ? getAffinityBadgeStyles(affinity as number) : null;
  const isContext = section.uuid === 'context';

  const isCompleted = progress === 100;

  return (
    <div
      id={isContext ? 'atlas-section-tab-context' : `atlas-section-tab-${index}`}
      data-selected={isSelected}
      className={clsx(
        'group relative flex shrink-0 items-center gap-2 px-4 py-3 text-sm font-medium whitespace-nowrap transition-colors',
        isSelected ? (isOther ? 'text-other-user' : 'text-primary') : 'text-muted-foreground hover:text-foreground',
        showTooltip ? 'z-50' : 'z-0',
      )}
    >
      <button
        onClick={onSelect}
        aria-current={isSelected ? 'true' : undefined}
        className="flex items-center gap-2 rounded-sm"
      >
        <span>{section.name}</span>
        {progress !== undefined &&
          !isContext &&
          (isCompleted ? (
            <span className="material-symbols-outlined text-[18px] text-green-500">check_circle</span>
          ) : (
            <span className="text-muted-foreground text-xs font-bold opacity-70 transition-colors">{progress}%</span>
          ))}
      </button>

      {section.description && (
        <div
          id={`atlas-section-help-${index}`}
          className="relative z-20 flex items-center"
          onMouseEnter={() => setShowTooltip(true)}
          onMouseLeave={() => setShowTooltip(false)}
        >
          <button
            type="button"
            onClick={e => {
              e.stopPropagation();
              setShowTooltip(!showTooltip);
            }}
            aria-label={`${tCommon('info')}: ${section.name}`}
            aria-expanded={showTooltip}
            className={clsx(
              // The circle is small, the area that answers to a finger is not.
              "relative flex h-4 w-4 cursor-help items-center justify-center rounded-full border text-[9px] font-bold transition-all before:absolute before:-inset-y-3.5 before:-right-3 before:-left-1.5 before:content-['']",
              isSelected
                ? 'border-current opacity-60 hover:opacity-100'
                : 'border-muted-foreground text-muted-foreground hover:border-foreground hover:text-foreground',
            )}
          >
            ?
          </button>

          <AnimatePresence>
            {showTooltip && (
              <Portal>
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  transition={{ duration: 0.2 }}
                  className="fixed inset-0 z-[9998] bg-black/60 backdrop-blur-sm md:hidden"
                  onClick={e => {
                    e.stopPropagation();
                    setShowTooltip(false);
                  }}
                />

                <motion.div
                  initial={{ opacity: 0, y: 5, scale: 0.95 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: 5, scale: 0.95 }}
                  transition={{ duration: 0.2 }}
                  className={clsx(
                    'fixed top-1/2 left-1/2 z-[9999] w-[90vw] max-w-sm -translate-x-1/2 -translate-y-1/2 cursor-default',
                    'bg-popover text-popover-foreground border-border max-h-[50vh] overflow-y-auto rounded-xl border p-5 shadow-2xl md:p-4',
                  )}
                  onClick={e => e.stopPropagation()}
                >
                  <div className="flex flex-col">
                    <div className="mb-3 flex shrink-0 items-center justify-between md:hidden">
                      <span className="text-sm font-bold tracking-wider uppercase">{tCommon('info')}</span>
                      <button
                        onClick={e => {
                          e.stopPropagation();
                          setShowTooltip(false);
                        }}
                        aria-label={t('close_modal')}
                        className="text-muted-foreground hover:text-foreground -m-2 flex size-11 items-center justify-center"
                      >
                        <span className="material-symbols-outlined text-lg">close</span>
                      </button>
                    </div>

                    <div>
                      <p className="text-base leading-relaxed font-normal whitespace-pre-line md:text-xs">
                        {section.description}
                      </p>
                    </div>
                  </div>
                </motion.div>
              </Portal>
            )}
          </AnimatePresence>
        </div>
      )}

      {affinityStyle && hasAffinity && (
        <span
          className={clsx(
            'ml-1 rounded border px-1.5 py-0.5 text-[10px] font-bold transition-all',
            affinityStyle.badgeClass,
            !isSelected && 'opacity-70 group-hover:opacity-100',
          )}
        >
          {Math.round(affinity as number)}%
        </span>
      )}

      {isSelected && (
        <motion.div
          layoutId="activeTab"
          className={clsx('absolute right-0 bottom-0 left-0 h-0.5', isOther ? 'bg-other-user' : 'bg-primary')}
        />
      )}
    </div>
  );
}

export function SectionTabs({
  sections,
  selectedId,
  onSelect,
  isLoading,
  affinityMap,
  variant = 'default',
  sectionProgressMap = {},
}: SectionTabsProps) {
  const row = useKeepInSight<HTMLDivElement>(selectedId);

  if (isLoading) {
    return (
      <div className="flex gap-4">
        <Skeleton className="h-12 flex-1 rounded-lg" />
        <Skeleton className="h-12 flex-1 rounded-lg" />
        <Skeleton className="h-12 flex-1 rounded-lg" />
      </div>
    );
  }

  return (
    // One row to swipe on a phone, however many sections the level has; they wrap where there is room.
    <div
      ref={row}
      className="border-border scroll-row flex gap-2 overflow-x-auto border-b md:flex-wrap md:overflow-visible"
    >
      {sections.map((sec, index) => {
        let affinity: number | null | undefined = undefined;
        if (affinityMap) {
          affinity = affinityMap[sec.uuid];
          if (affinity === undefined && sec.uuid) {
            const simpleUuid = sec.uuid.replace(/-/g, '');
            affinity = affinityMap[simpleUuid];
          }
        }

        const progress = sectionProgressMap[sec.uuid];

        return (
          <SectionTab
            key={sec.uuid}
            section={sec}
            isSelected={selectedId === sec.uuid}
            onSelect={() => onSelect(sec.uuid)}
            affinity={affinity}
            variant={variant}
            index={index}
            progress={progress}
          />
        );
      })}
    </div>
  );
}
