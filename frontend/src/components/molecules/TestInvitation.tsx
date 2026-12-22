import { useLocale } from 'next-intl';
import { Link } from '@/components/atoms/SmartLink';
import { button } from '@/components/atoms/button-variants';

/** Takes a reader who came from a search engine to the quick test. */
export function TestInvitation({ title, text, label }: { title: string; text: string; label: string }) {
  const locale = useLocale();
  return (
    <aside className="border-border bg-card flex flex-col gap-5 rounded-2xl border p-6 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h2 className="text-lg font-bold">{title}</h2>
        <p className="text-muted-foreground mt-1 text-sm leading-relaxed">{text}</p>
      </div>
      <Link href={`/${locale}/test`} className={button({ size: 'lg', className: 'shrink-0' })}>
        {label}
      </Link>
    </aside>
  );
}
