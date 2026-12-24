'use client';

import { useCallback, useEffect, useRef } from 'react';
import { clsx } from 'clsx';
import { useTranslations } from 'next-intl';
import { Button } from '@/components/atoms/Button';
import { QUICK_VALUES } from '@/hooks/controllers/useQuickTest';
import { axisSides } from '@/lib/domain/axis-sides';
import type { QuickTestAxis } from '@/lib/client/services/QuickTestService';
import type { AnswerData } from '@/types/atlas';

/** How far a named stance can be from one of the answers and still be an example of it. */
const STANCE_REACH = 15;

type Choice = (typeof QUICK_VALUES)[number] | 'indifferent';

interface QuickTestQuestionProps {
  axis: QuickTestAxis;
  answer?: AnswerData;
  index: number;
  total: number;
  comparing: boolean;
  onChoose: (value: Choice) => void;
  onClear: () => void;
  onNext: () => void;
  onPrevious?: () => void;
}

const SIZES = [
  'size-11 min-[360px]:size-14 sm:size-16',
  'size-10 min-[360px]:size-11 sm:size-13',
  'size-8 min-[360px]:size-9 sm:size-10',
  'size-10 min-[360px]:size-11 sm:size-13',
  'size-11 min-[360px]:size-14 sm:size-16',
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
  onClear,
  onNext,
  onPrevious,
}: QuickTestQuestionProps) {
  const t = useTranslations('QuickTest');
  const heading = useRef<HTMLHeadingElement>(null);
  const selected: Choice | undefined = answer?.is_indifferent
    ? 'indifferent'
    : typeof answer?.value === 'number'
      ? nearest(answer.value)
      : undefined;

  useEffect(() => {
    // A new question replaces the previous one: move there whoever follows the page by voice or keyboard.
    if (index > 0) heading.current?.focus({ preventScroll: true });
  }, [index]);

  const sides = axisSides(axis);
  // Choosing the same answer again removes it.
  const toggle = useCallback(
    (value: Choice) => (value === selected ? onClear() : onChoose(value)),
    [onChoose, onClear, selected],
  );

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.altKey || event.ctrlKey || event.metaKey || event.repeat) return;
      const target = event.target as HTMLElement;
      const number = Number(event.key);
      if (number >= 1 && number <= QUICK_VALUES.length) toggle(QUICK_VALUES[number - 1]);
      else if (event.key === '0') toggle('indifferent');
      else if (event.key === 'Enter' && selected !== undefined && !target.closest('button, a')) onNext();
      else if (event.key === 'Backspace' && !target.closest('input:not([type="radio"]), textarea')) onPrevious?.();
      else return;
      event.preventDefault();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [toggle, onNext, onPrevious, selected]);

  const labels: Record<(typeof QUICK_VALUES)[number], string> = {
    [-80]: t('strongly', { side: axis.left_label ?? '' }),
    [-40]: t('rather', { side: axis.left_label ?? '' }),
    0: t('middle'),
    40: t('rather', { side: axis.right_label ?? '' }),
    80: t('strongly', { side: axis.right_label ?? '' }),
  };

  // The five answers are not exactly where the stances are, only next to them.
  const example =
    typeof selected === 'number'
      ? axis.midpoints?.find(({ value }) => Math.abs(value - selected) <= STANCE_REACH)?.label
      : undefined;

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
        // A marked radio reports no change when it is pressed again, only the click.
        onClick={() => {
          if (selected === value) onClear();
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
        <h1 ref={heading} tabIndex={-1} className="text-2xl leading-tight font-black outline-none sm:text-3xl">
          {axis.name}
        </h1>

        <fieldset className="mt-auto min-w-0 space-y-5 sm:mt-0">
          <legend className="sr-only">{axis.name}</legend>
          <div className="grid grid-cols-2 gap-6 text-sm leading-snug">
            {[
              { label: axis.left_label, meaning: sides.left, align: '' },
              { label: axis.right_label, meaning: sides.right, align: 'text-right' },
            ].map(({ label, meaning, align }) => (
              <div key={align} className={clsx('space-y-1.5 break-words', align)}>
                <p className="font-bold sm:text-base">{label}</p>
                {meaning && <p className="text-muted-foreground">{meaning}</p>}
              </div>
            ))}
          </div>
          <div className="flex items-center justify-between gap-1">
            {QUICK_VALUES.map((value, position) =>
              option(
                value,
                labels[value],
                <span
                  aria-hidden="true"
                  className={clsx(
                    'flex shrink-0 items-center justify-center rounded-full border-[3px] transition-colors',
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
          <div
            className={clsx(
              'flex flex-col items-center gap-1 text-center text-sm',
              axis.midpoints?.length ? 'min-h-28' : 'min-h-16',
            )}
          >
            <p aria-hidden="true" className="text-muted-foreground">
              {selected === undefined ? t('choose') : selected === 'indifferent' ? t('indifferent') : labels[selected]}
            </p>
            {example && (
              <p aria-live="polite" className="text-foreground text-base leading-snug font-semibold text-balance">
                {t('example', { stance: example })}
              </p>
            )}
            {selected !== undefined && (
              <button
                type="button"
                onClick={() => {
                  onClear();
                  heading.current?.focus({ preventScroll: true });
                }}
                className="text-primary min-h-9 rounded-sm px-2 font-semibold underline-offset-4 hover:underline"
              >
                {t('clear')}
              </button>
            )}
          </div>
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

        {/* Within reach on a phone, however long the question is. */}
        <div className="bg-card border-border sticky bottom-0 -mx-5 -mb-5 flex items-center justify-between gap-3 rounded-b-2xl border-t px-5 py-3 sm:static sm:m-0 sm:border-0 sm:p-0">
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
