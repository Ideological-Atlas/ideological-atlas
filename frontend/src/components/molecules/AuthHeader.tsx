import Image from 'next/image';
import { useTranslations } from 'next-intl';
import { cn } from '@/lib/utils';

interface AuthHeaderProps {
  title: string;
  subtitle: string;
  className?: string;
}

export function AuthHeader({ title, subtitle, className }: AuthHeaderProps) {
  const t = useTranslations('Common');

  return (
    <div className={cn('mb-8 flex flex-col items-center text-center', className)}>
      <div className="bg-primary/5 mb-4 flex h-12 w-12 items-center justify-center rounded-xl">
        <Image src="/logo.svg" unoptimized alt={t('ideological_atlas')} width={32} height={32} className="size-8" />
      </div>
      <h1 className="text-foreground text-2xl font-bold tracking-tight">{title}</h1>
      <p className="text-muted-foreground mt-2 text-sm">{subtitle}</p>
    </div>
  );
}
