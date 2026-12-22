'use client';

import { useCallback, useEffect, useRef } from 'react';
import { clsx } from 'clsx';
import { useTranslations } from 'next-intl';
import { Button } from '@/components/atoms/Button';
import { QUICK_VALUES } from '@/hooks/controllers/useQuickTest';
import type { QuickTestAxis } from '@/lib/client/services/QuickTestService';
import type { AnswerData } from '@/types/atlas';

type Choice = (typeof QUICK_VALUES)[number] | 'indifferent';

interface QuickTestQuestionProps {
  axis: QuickTestAxis;
  answer?: AnswerData;
  index: number;
  total: number;
  comparing: boolean;
  onChoose: (value: Choice) => void;
  onNext: () => void;
  onPrevious?: () => void;
}

const ADVANCE_MS = 260;
const SIZES = [
  'size-14 sm:size-16',
  'size-11 sm:size-13',
  'size-9 sm:size-10',
  'size-11 sm:size-13',
  'size-14 sm:size-16',
];

/** The offered position closest to an answer given with the full slider. */
const nearest = (value: number) =>
  QUICK_VALUES.reduce((best, option) => (Math.abs(option - value) < Math.abs(best - value) ? option : best));

export function QuickTestQuestion({
  axis,
  answer,
  index,
  total,
  comparing,
  onChoose,
  onNext,
  onPrevious,
}: QuickTestQuestionProps) {
  const t = useTranslations('QuickTest');
  const heading = useRef<HTMLHeadingElement>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const selected: Choice | undefined = answer?.is_indifferent
    ? 'indifferent'
    : typeof answer?.value === 'number'
      ? nearest(answer.value)
      : undefined;

  useEffect(() => {
    // A new question replaces the previous one: move there whoever follows the page by voice or keyboard.
    if (index > 0) heading.current?.focus({ preventScroll: true });
    return () => clearTimeout(timer.current);
  }, [index]);

  const chooseAndAdvance = useCallback(
    (value: Choice) => {
      onChoose(value);
      clearTimeout(timer.current);
      timer.current = setTimeout(onNext, ADVANCE_MS);
    },
    [onChoose, onNext],
  );

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.altKey || event.ctrlKey || event.metaKey || event.repeat) return;
      const target = event.target as HTMLElement;
      const number = Number(event.key);
      if (number >= 1 && number <= QUICK_VALUES.length) chooseAndAdvance(QUICK_VALUES[number - 1]);
      else if (event.key === '0') chooseAndAdvance('indifferent');
      else if (event.key === 'Enter' && selected !== undefined && !target.closest('button, a')) onNext();
      else if (event.key === 'Backspace' && !target.closest('input:not([type="radio"]), textarea')) onPrevious?.();
      else return;
      event.preventDefault();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [chooseAndAdvance, onNext, onPrevious, selected]);

  const labels: Record<(typeof QUICK_VALUES)[number], string> = {
    [-80]: t('strongly', { side: axis.left_label ?? '' }),
    [-40]: t('rather', { side: axis.left_label ?? '' }),
    0: t('middle'),
    40: t('rather', { side: axis.right_label ?? '' }),
    80: t('strongly', { side: axis.right_label ?? '' }),
  };

  const option = (value: Choice, label: string, content: React.ReactNode, className: string) => (
    <label
      key={value}
      title={label}
      className={clsx(
        'flex cursor-pointer items-center justify-center transition-colors',
        'has-focus-visible:outline-ring has-focus-visible:outline-2 has-focus-visible:outline-offset-2',
        className,
      )}
    >
      <input
        type="radio"
        name={`quick-${axis.uuid}`}
        className="sr-only"
        aria-label={label}
        checked={selected === value}
        onChange={() => onChoose(value)}
        // Arrow keys also fire a click, with no pointer behind it: only a tap moves on by itself.
        onClick={event => {
          if (event.detail > 0) chooseAndAdvance(value);
        }}
      />
      {content}
    </label>
  );

  return (
    <>
      <div className="space-y-2">
        <div className="flex items-baseline justify-between gap-4 text-sm">
          <p className="text-foreground shrink-0 font-bold" aria-live="polite">
            {t('progress', { index: index + 1, total })}
          </p>
          <p className="text-muted-foreground text-right">{comparing ? t('comparing') : t('duration')}</p>
        </div>
        <div
          role="progressbar"
          aria-label={t('progress_label')}
          aria-valuemin={0}
          aria-valuemax={total}
          aria-valuenow={index}
          className="bg-secondary h-2 overflow-hidden rounded-full"
        >
          <div
            className="bg-primary h-full rounded-full transition-[width] duration-300"
            style={{ width: `${(index / total) * 100}%` }}
          />
        </div>
      </div>

      <section className="border-border bg-card flex flex-1 flex-col gap-8 rounded-2xl border p-5 shadow-sm sm:flex-none sm:p-8">
        <div className="space-y-3">
          <h1 ref={heading} tabIndex={-1} className="text-2xl leading-tight font-black outline-none sm:text-3xl">
            {axis.name}
          </h1>
          {axis.description && (
            <p className="text-muted-foreground leading-relaxed whitespace-pre-line">{axis.description}</p>
          )}
        </div>

        <fieldset className="mt-auto space-y-5 sm:mt-0">
          <legend className="sr-only">{axis.name}</legend>
          <div aria-hidden="true" className="grid grid-cols-2 gap-6 text-sm leading-snug font-bold sm:text-base">
            <span className="break-words">{axis.left_label}</span>
            <span className="text-right break-words">{axis.right_label}</span>
          </div>
          <div className="flex items-center justify-between gap-1">
            {QUICK_VALUES.map((value, position) =>
              option(
                value,
                labels[value],
                <span
                  aria-hidden="true"
                  className={clsx(
                    'flex items-center justify-center rounded-full border-[3px] transition-colors',
                    SIZES[position],
                    selected === value
                      ? 'border-primary bg-primary text-primary-foreground'
                      : 'border-muted-foreground/50 hover:border-primary hover:bg-primary/10',
                  )}
                >
                  {selected === value && <span className="material-symbols-outlined">check</span>}
                </span>,
                'min-h-16 min-w-11 flex-1 rounded-full',
              ),
            )}
          </div>
          <p aria-hidden="true" className="text-muted-foreground min-h-10 text-center text-sm">
            {selected === undefined || selected === 'indifferent' ? t('choose') : labels[selected]}
          </p>
          {option(
            'indifferent',
            t('indifferent'),
            <span className="text-sm font-bold">{t('indifferent')}</span>,
            clsx(
              'min-h-11 rounded-lg border px-4',
              selected === 'indifferent'
                ? 'border-primary bg-primary text-primary-foreground'
                : 'border-border hover:bg-secondary',
            ),
          )}
        </fieldset>

        <div className="flex items-center justify-between gap-3">
          <Button variant="ghost" onClick={onPrevious} disabled={!onPrevious}>
            <span aria-hidden="true" className="material-symbols-outlined text-[20px]">
              arrow_back
            </span>
            {t('previous')}
          </Button>
          <Button variant={selected === undefined ? 'ghost' : 'primary'} onClick={onNext}>
            {selected === undefined ? t('skip') : index === total - 1 ? t('finish') : t('next')}
            <span aria-hidden="true" className="material-symbols-outlined text-[20px]">
              arrow_forward
            </span>
          </Button>
        </div>
      </section>
      <p className="text-muted-foreground hidden text-center text-xs [@media(hover:hover)]:block">{t('keyboard')}</p>
    </>
  );
}
