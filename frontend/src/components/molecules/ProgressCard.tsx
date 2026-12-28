'use client';

import { clsx } from 'clsx';
import { Button } from '@/components/atoms/Button';
import { useTranslations } from 'next-intl';

interface ProgressCardProps {
  label: string;
  percentage: number;
  className?: string;
  onShare?: () => void;
  isSharing?: boolean;
  variant?: 'default' | 'other';
  isLoading?: boolean;
}

export function ProgressCard({
  label,
  percentage,
  className,
  onShare,
  isSharing,
  variant = 'default',
  isLoading = false,
}: ProgressCardProps) {
  const t = useTranslations('Atlas');
  const isOther = variant === 'other';

  return (
    <div
      className={clsx(
        'bg-card border-border flex items-center gap-4 rounded-2xl border p-4 shadow-sm',
        'lg:flex-col lg:items-stretch lg:gap-5 lg:p-5',
        className,
      )}
    >
      <div className="flex min-w-0 flex-1 flex-col gap-2 lg:gap-3">
        <div className="flex items-center justify-between gap-3">
          <span className="text-muted-foreground min-w-0 text-sm font-medium">{label}</span>
          {isLoading ? (
            <span
              className={clsx(
                'material-symbols-outlined animate-spin text-lg',
                isOther ? 'text-other-user' : 'text-primary',
              )}
            >
              progress_activity
            </span>
          ) : (
            <span className={clsx('text-lg font-black', isOther ? 'text-other-user' : 'text-primary')}>
              {percentage}%
            </span>
          )}
        </div>
        <div className="bg-secondary h-2.5 w-full overflow-hidden rounded-full">
          <div
            className={clsx(
              'h-full rounded-full transition-all duration-700 ease-out',
              isOther ? 'bg-other-user' : 'bg-primary',
            )}
            style={{ width: `${isLoading ? 0 : percentage}%` }}
          />
        </div>
      </div>

      {onShare && (
        <div id="atlas-share-btn" className="shrink-0">
          {/* Only the icon beside the bar on a phone; the name stays for whoever does not see it. */}
          <Button
            variant="outline"
            className="border-border hover:bg-secondary size-11 min-w-0 p-0 lg:h-10 lg:w-full lg:px-4"
            onClick={onShare}
            aria-busy={isSharing}
            disabled={isLoading || isSharing}
          >
            <span
              aria-hidden="true"
              className={clsx('material-symbols-outlined text-[20px] lg:text-[18px]', isSharing && 'animate-spin')}
            >
              {isSharing ? 'progress_activity' : 'share'}
            </span>
            <span className="sr-only lg:not-sr-only">{t('share_button')}</span>
          </Button>
        </div>
      )}
    </div>
  );
}
