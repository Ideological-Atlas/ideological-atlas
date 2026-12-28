'use client';

import { useLocale } from 'next-intl';
import { Link } from '@/components/atoms/SmartLink';
import { button } from '@/components/atoms/button-variants';
import { useAnswerStage } from '@/hooks/features/useAnswerStage';

interface TestInvitationProps {
  title: string;
  text: string;
  label: string;
  comparable: { href: string; text: string; label: string };
}

/** Takes a reader who came from a search engine to the quick test, or to the comparison when there are answers. */
export function TestInvitation({ title, text, label, comparable }: TestInvitationProps) {
  const locale = useLocale();
  const invitation = useAnswerStage() === 'comparable' ? comparable : { href: `/${locale}/test`, text, label };
  return (
    <aside className="border-border bg-card flex flex-col gap-5 rounded-2xl border p-6 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h2 className="text-lg font-bold">{title}</h2>
        <p className="text-muted-foreground mt-1 text-sm leading-relaxed">{invitation.text}</p>
      </div>
      <Link href={invitation.href} className={button({ size: 'lg', className: 'shrink-0' })}>
        {invitation.label}
      </Link>
    </aside>
  );
}
