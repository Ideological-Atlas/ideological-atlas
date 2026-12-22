import { useTranslations } from 'next-intl';
import { AtlasMedia } from '@/components/molecules/AtlasMedia';
import type { EntityCard } from '@/lib/client/models/EntityCard';
import { EntityCardActions } from './EntityCardActions';

const CARD_IMAGE_SIZES = '(min-width: 1280px) 290px, (min-width: 1024px) 31vw, (min-width: 640px) 46vw, 92vw';

export function EncyclopediaCard({
  entity,
  onOpen,
  priority,
}: {
  entity: EntityCard;
  onOpen: (uuid: string) => void;
  priority: boolean;
}) {
  const t = useTranslations('Connected');
  const tCatalogue = useTranslations('Catalogue');
  return (
    <article className="border-border bg-card hover:border-primary/60 has-[>button:focus-visible]:outline-ring group relative flex min-w-0 flex-col rounded-xl border shadow-sm transition-[border-color,box-shadow] hover:shadow-lg has-[>button:focus-visible]:outline-2 has-[>button:focus-visible]:outline-offset-2">
      <div className="bg-muted relative flex h-40 items-center justify-center overflow-hidden rounded-t-xl">
        <AtlasMedia entity={entity} sizes={CARD_IMAGE_SIZES} priority={priority} />
        <span
          aria-hidden="true"
          className="bg-background/90 text-foreground absolute right-3 bottom-3 rounded-full px-3 py-1 text-xs font-bold opacity-0 shadow-sm transition-opacity group-focus-within:opacity-100 group-hover:opacity-100"
        >
          {t('quick_view')}
        </span>
      </div>
      <div className="flex flex-1 flex-col gap-3 p-4">
        <p className="text-primary text-xs font-semibold">{t(`category_${entity.entity_type}`)}</p>
        <h2 className="group-hover:text-primary text-lg font-bold break-words transition-colors">{entity.name}</h2>
        <p className="text-muted-foreground line-clamp-3 text-sm leading-relaxed">{entity.description}</p>
      </div>
      {/* Covers the card up to its links, so nothing that can be pressed is inside another control. */}
      <button
        type="button"
        aria-label={tCatalogue('quick_view_of', { name: entity.name })}
        onClick={() => onOpen(entity.uuid)}
        className="absolute inset-0 cursor-pointer rounded-xl outline-none"
      />
      <EntityCardActions entity={entity} publishedProfileUuids={entity.published_profile_uuids} />
    </article>
  );
}
