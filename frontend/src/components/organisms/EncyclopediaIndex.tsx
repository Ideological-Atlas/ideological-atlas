import { useLocale, useTranslations } from 'next-intl';
import { entityHref } from '@/lib/entity-links';

interface IndexEntry {
  uuid: string;
  slug?: string | null;
  name: string;
}

const letterOf = (name: string) => {
  const first =
    name
      .normalize('NFD')
      .replace(/[^\p{L}\p{N}]/gu, '')[0]
      ?.toUpperCase() ?? '#';
  return /[A-Z]/.test(first) ? first : '#';
};

/** Every entity in one page: the shortest way to any of them for people and for search engines. */
export function EncyclopediaIndex({ entities }: { entities: IndexEntry[] }) {
  const locale = useLocale();
  const t = useTranslations('Catalogue');
  const letters = new Map<string, IndexEntry[]>();
  for (const entity of [...entities].sort((a, b) => a.name.localeCompare(b.name, locale))) {
    const letter = letterOf(entity.name);
    letters.set(letter, [...(letters.get(letter) ?? []), entity]);
  }
  // Names starting with a sign sort before the letter they are filed under.
  const groups = [...letters].sort(([a], [b]) => a.localeCompare(b));
  return (
    <>
      <header className="max-w-3xl space-y-3">
        <h1 className="text-4xl font-black tracking-tight">{t('index_title')}</h1>
        <p className="text-muted-foreground leading-relaxed">
          {entities.length ? t('index_intro', { count: entities.length }) : t('index_empty')}
        </p>
      </header>
      {groups.length > 0 && (
        // On a phone the list is very long: the letters stay at hand under the header, in a row to swipe.
        <nav
          aria-label={t('index_letters')}
          className="bg-background/95 border-border sticky top-[76px] z-30 -mx-5 mt-6 border-b px-5 py-2 backdrop-blur md:static md:mx-0 md:border-0 md:bg-transparent md:p-0 md:backdrop-blur-none"
        >
          <ul className="scroll-row flex gap-1 overflow-x-auto md:flex-wrap md:overflow-visible">
            {groups.map(([letter]) => (
              <li key={letter} className="shrink-0">
                <a
                  href={`#letter-${letter}`}
                  className="border-border hover:border-primary hover:text-primary inline-flex size-11 items-center justify-center rounded-lg border font-bold transition-colors"
                >
                  {letter}
                </a>
              </li>
            ))}
          </ul>
        </nav>
      )}
      {groups.map(([letter, entries]) => (
        <section key={letter} id={`letter-${letter}`} className="mt-10 scroll-mt-18 md:scroll-mt-2">
          <h2 className="border-border mb-2 border-b pb-2 text-2xl font-black">{letter}</h2>
          <ul className="gap-x-8 sm:columns-2 lg:columns-3">
            {entries.map(entity => (
              <li key={entity.uuid} className="break-inside-avoid">
                {/* Plain links: hundreds of client components would weigh more than the list. */}
                <a
                  href={entityHref(locale, entity)}
                  className="hover:text-primary flex min-h-11 items-center py-1 underline-offset-4 hover:underline"
                >
                  {entity.name}
                </a>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </>
  );
}
