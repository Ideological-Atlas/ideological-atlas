'use client';

import { useState, useEffect } from 'react';
import { useTranslations } from 'next-intl';
import { clsx } from 'clsx';
import { motion } from 'framer-motion';
import { Dropdown } from '@/components/atoms/Dropdown';
import { Button } from '@/components/atoms/Button';
import { Input } from '@/components/atoms/Input';
import { OptionChips } from '@/components/atoms/OptionChips';
import { DependencyBadge } from '@/components/atoms/DependencyBadge';
import { IndifferentCheckbox } from '@/components/atoms/IndifferentCheckbox';
import { SourceList } from '@/components/molecules/SourceList';
import type { IdeologyConditioner } from '@/lib/client/models/IdeologyConditioner';
import type { Source } from '@/lib/client/models/Source';
import { TypeEnum } from '@/lib/client/models/TypeEnum';
import { INDIFFERENT, isIndifferentAnswer } from '@/lib/domain/atlas-visibility';
import { chosenOptions, toggleOption, type OptionGroups } from '@/lib/domain/context-options';

interface ConditionerCardProps {
  conditioner: IdeologyConditioner & { multiple?: boolean | null; option_groups?: OptionGroups | null };
  onSave?: (uuid: string, value: string) => void;
  onReset?: (uuid: string) => void;
  answer?: string;
  ideologyJustification?: string;
  justificationId?: string;
  otherAnswer?: string;
  otherJustification?: string;
  otherSourceIds?: string[];
  otherSources?: Source[];
  targetUsername?: string;
  dependencyNames: string[];
  readOnly?: boolean;
  variant?: 'default' | 'other';
}

export function ConditionerCard({
  conditioner,
  onSave,
  onReset,
  answer,
  ideologyJustification,
  justificationId,
  otherAnswer,
  otherJustification,
  otherSourceIds,
  otherSources,
  targetUsername,
  dependencyNames,
  readOnly = false,
  variant = 'default',
}: ConditionerCardProps) {
  const t = useTranslations('Atlas');
  const [selected, setValue] = useState(answer || '');
  const isIndifferent = isIndifferentAnswer(selected);
  // It has its own control, so the others show nothing chosen.
  const value = isIndifferent ? '' : selected;
  const options = conditioner.accepted_values?.filter((option: unknown) => !isIndifferentAnswer(option));
  const [isDropdownOpen, setIsDropdownOpen] = useState(false);
  const isAnswered = !!answer;
  const isOther = variant === 'other';

  useEffect(() => {
    if (answer !== undefined) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setValue(answer);
    } else {
      setValue('');
    }
  }, [answer]);

  const handleChange = (newValue: string) => {
    if (readOnly || !onSave) return;
    setValue(newValue);
    onSave(conditioner.uuid, newValue);
  };

  const handleToggle = (option: string) => {
    const next = toggleOption(value, option, options, conditioner.option_groups ?? {});
    if (next) handleChange(next);
    else handleReset();
  };

  const handleReset = () => {
    if (readOnly || !onReset) return;
    setValue('');
    onReset(conditioner.uuid);
  };

  const activeBorder = isOther ? 'border-other-user' : 'border-primary';
  const activeBg = isOther ? 'bg-other-user/5' : 'bg-primary/5';
  const activeTitle = isOther ? 'text-other-user' : 'text-primary';
  const activeCheckText = isOther ? 'text-other-user' : 'text-green-600';
  const activeCheckBg = isOther ? 'bg-other-user/20' : 'bg-green-500/20';

  const activeBtnVariant = !readOnly && isOther ? 'primary' : isOther ? 'other' : 'primary';

  const renderInput = () => {
    if (conditioner.type === TypeEnum.BOOLEAN) {
      return (
        <div role="group" aria-label={conditioner.name} className="flex gap-4">
          <Button
            aria-pressed={value === 'true'}
            variant={value === 'true' ? activeBtnVariant : 'secondary'}
            onClick={() => handleChange('true')}
            className="w-24"
            disabled={readOnly}
          >
            {t('yes')}
          </Button>
          <Button
            aria-pressed={value === 'false'}
            variant={value === 'false' ? activeBtnVariant : 'secondary'}
            onClick={() => handleChange('false')}
            className="w-24"
            disabled={readOnly}
          >
            {t('no')}
          </Button>
        </div>
      );
    }
    if (conditioner.multiple && options?.length) {
      return (
        <OptionChips
          options={options}
          chosen={chosenOptions(value)}
          onToggle={handleToggle}
          label={conditioner.name}
          hint={t('several_options')}
          disabled={readOnly}
          variant={activeBtnVariant === 'other' ? 'other' : 'default'}
        />
      );
    }

    if (options?.length) {
      if (readOnly) {
        return (
          <div className="border-border bg-muted text-muted-foreground w-full max-w-xs rounded-lg border px-3 py-2 text-sm font-medium">
            {value || (isIndifferent ? t('indifferent_status') : t('select_placeholder'))}
          </div>
        );
      }
      return (
        <div className="w-full max-w-xs">
          <Dropdown
            value={value || t('select_placeholder')}
            options={options}
            onChange={val => handleChange(String(val))}
            label={t('options_label')}
            suffix=""
            onOpenChange={setIsDropdownOpen}
            align="end"
            variant={!readOnly && isOther ? 'default' : variant}
          />
        </div>
      );
    }
    switch (conditioner.type) {
      case TypeEnum.NUMERIC:
      case TypeEnum.SCALE:
        return (
          <div className="w-full max-w-xs">
            <Input
              type="number"
              aria-label={conditioner.name}
              value={value}
              onChange={e => handleChange(e.target.value)}
              placeholder={t('numeric_placeholder')}
              disabled={readOnly}
            />
          </div>
        );

      default:
        return (
          <div className="w-full">
            <Input
              type="text"
              aria-label={conditioner.name}
              value={value}
              onChange={e => handleChange(e.target.value)}
              placeholder={t('text_placeholder')}
              disabled={readOnly}
            />
          </div>
        );
    }
  };

  const formatOtherAnswer = (val: string) => {
    if (isIndifferentAnswer(val)) return t('indifferent_status');
    if (conditioner.type === TypeEnum.BOOLEAN) {
      return val === 'true' ? t('yes') : t('no');
    }
    return chosenOptions(val).join(', ');
  };

  const targetLabel = targetUsername ? `@${targetUsername}` : t('anonymous_user');

  return (
    <div
      data-testid="conditioner-card"
      className={clsx(
        'relative flex flex-col gap-5 rounded-xl border p-4 shadow-sm transition-all duration-300 sm:gap-6 sm:p-6',
        !readOnly && 'hover:shadow-md',
        isAnswered ? `${activeBorder} ${activeBg}` : 'bg-card border-border',
        isDropdownOpen ? 'z-50' : 'z-0',
      )}
    >
      <DependencyBadge names={dependencyNames} variant={variant} />

      <div className="flex items-start justify-between gap-4">
        <div className="flex flex-col gap-1">
          <div className="flex items-center gap-2">
            <h4 className={clsx('text-lg font-bold', isAnswered ? activeTitle : 'text-foreground')}>
              {conditioner.name}
            </h4>
            {isAnswered && (
              <motion.div
                initial={{ scale: 0 }}
                animate={{ scale: 1 }}
                className={clsx('flex items-center justify-center rounded-full p-0.5', activeCheckBg)}
              >
                <span className={clsx('material-symbols-outlined text-[18px] font-bold', activeCheckText)}>check</span>
              </motion.div>
            )}
          </div>
          {conditioner.description && (
            <p className="text-muted-foreground text-sm leading-relaxed">{conditioner.description}</p>
          )}
        </div>

        {!readOnly && isAnswered && (
          <button
            type="button"
            onClick={handleReset}
            title={t('reset_label')}
            aria-label={t('reset_label')}
            className="text-muted-foreground hover:bg-secondary hover:text-foreground mr-8 flex h-8 w-8 items-center justify-center rounded-full transition-colors md:mr-0"
          >
            <span aria-hidden="true" className="material-symbols-outlined text-[20px]">
              restart_alt
            </span>
          </button>
        )}
      </div>

      <div className="relative z-10 flex flex-col gap-4">
        {renderInput()}

        {onSave && (
          <IndifferentCheckbox
            checked={isIndifferent}
            onToggle={() => (isIndifferent ? handleReset() : handleChange(INDIFFERENT))}
            disabled={readOnly}
          />
        )}

        {!readOnly && isOther && otherAnswer && (
          <div
            data-testid="other-answer"
            className="bg-other-user/10 border-other-user/20 mt-2 flex items-center gap-2 rounded-lg border px-3 py-2 text-sm"
          >
            <span className="text-other-user font-bold">{targetLabel}:</span>
            <span className="text-foreground font-medium">{formatOtherAnswer(otherAnswer)}</span>
          </div>
        )}

        {isOther && otherAnswer && otherJustification && (
          <details className="border-border border-t pt-3 text-sm">
            <summary className="text-muted-foreground cursor-pointer">{t('context_justification_label')}</summary>
            <div className="mt-4 space-y-3">
              <div className="space-y-3 leading-relaxed">
                <p className="text-foreground font-semibold">{t('context_why')}</p>
                {otherJustification
                  .split(/\n{1,}/)
                  .map(paragraph => paragraph.trim())
                  .filter(Boolean)
                  .map((paragraph, index) => (
                    <p key={index}>{paragraph}</p>
                  ))}
              </div>
              {otherSourceIds?.length ? (
                <div className="space-y-2">
                  <p className="text-muted-foreground text-xs">{t('context_sources')}</p>
                  <SourceList
                    ids={otherSourceIds}
                    sources={otherSources ?? []}
                    emptyLabel={t('context_sources_pending')}
                  />
                </div>
              ) : null}
            </div>
          </details>
        )}

        {ideologyJustification && (isOther ? !!otherAnswer : isAnswered) && (
          <aside
            id={justificationId}
            className="border-primary/20 bg-primary/5 text-muted-foreground rounded-lg border px-4 py-3"
          >
            <p className="text-primary mb-1 text-xs font-bold tracking-wider uppercase">
              {t('ideology_justification_label')}
            </p>
            <p className="text-sm leading-relaxed whitespace-pre-line">{ideologyJustification}</p>
          </aside>
        )}
      </div>
    </div>
  );
}
