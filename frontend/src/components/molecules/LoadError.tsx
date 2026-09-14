'use client';

import { useTranslations } from 'next-intl';
import { Button } from '@/components/atoms/Button';

export function LoadError({ onRetry }: { onRetry: () => void }) {
  const t = useTranslations('Common');
  return (
    <div role="alert" className="mx-auto flex max-w-lg flex-col items-center gap-4 p-8 text-center">
      <p>{t('load_failed')}</p>
      <Button onClick={onRetry}>{t('retry')}</Button>
    </div>
  );
}
