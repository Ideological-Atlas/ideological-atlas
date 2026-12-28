'use client';

import type { ReactNode } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { Link } from '@/components/atoms/SmartLink';
import { useAnswerStage } from '@/hooks/features/useAnswerStage';

interface AnswersLinkProps {
  to: 'affinities' | 'atlas';
  label: string;
  className?: string;
  children?: ReactNode;
}

export function AnswersLink({ to, label, className, children }: AnswersLinkProps) {
  const t = useTranslations('Common');
  const locale = useLocale();
  const stage = useAnswerStage();
  const [href, text] =
    to === 'affinities'
      ? stage === 'comparable'
        ? ['/atlas/discovery', t('my_affinities')]
        : ['/test', label]
      : ['/atlas', stage === 'none' ? label : t('my_atlas')];

  return (
    <Link href={`/${locale}${href}`} className={className}>
      {text}
      {children}
    </Link>
  );
}
